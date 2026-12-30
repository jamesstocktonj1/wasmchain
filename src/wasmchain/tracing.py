"""Send LangChain and LangGraph runs to LangSmith over ``wasi:otel``.

Each run (the graph, a node, a model call, a tool call) becomes one span,
described with the attributes LangSmith's OpenTelemetry ingestion reads. The
spans go to the host through ``wasi:otel/tracing``, and the host exports them,
so the component makes no requests of its own and never holds an API key.

Pass a tracer with each call::

    await graph.ainvoke(state, config={"callbacks": [LangSmithTracer()]})

Leave ``LANGSMITH_TRACING`` unset: it turns on the ``langsmith`` client's own
tracer, which uploads from a background thread, and the guest has no threads.

``LANGSMITH_HIDE_INPUTS`` and ``LANGSMITH_HIDE_OUTPUTS`` set to ``true`` keep
run inputs and outputs out of the spans.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from typing import Any

from langchain_core.tracers.base import BaseTracer
from langchain_core.tracers.schemas import Run
from wit.imports.wasi.clocks_v0_2.wall_clock import Datetime
from wit.imports.wasi.otel_v0_2_0_rc_2 import tracing as otel
from wit.imports.wasi.otel_v0_2_0_rc_2.types import InstrumentationScope, KeyValue

__all__ = ["LangSmithTracer"]

_SCOPE = InstrumentationScope(name="wasmchain", version=None, schema_url=None, attributes=[])
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
# gen_ai.operation.name, for the run types that have a well-known one.
_OPERATIONS = {"llm": "chat", "tool": "execute_tool", "embedding": "embeddings"}


def _datetime(when: datetime) -> Datetime:
    since = when - _EPOCH
    return Datetime(seconds=since // timedelta(seconds=1), nanoseconds=since.microseconds * 1000)


def _default(value: Any) -> Any:
    """For what ``json`` cannot encode: pydantic models such as messages, and the rest."""
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return str(value)


def _json(value: Any) -> str:
    try:
        return json.dumps(value, default=_default)
    except (TypeError, ValueError):  # non-string keys, cycles
        return json.dumps(str(value))


def _attribute(key: str, value: Any) -> KeyValue:
    # A wasi:otel value is itself JSON encoded, so a string is quoted.
    return KeyValue(key=key, value=_json(value))


def _span_context(run: Run) -> otel.SpanContext:
    return otel.SpanContext(
        trace_id=run.trace_id.hex,
        # The end of a UUIDv7 is its random part; the start is a timestamp.
        span_id=run.id.hex[-16:],
        trace_flags=otel.TraceFlags.SAMPLED,
        is_remote=False,
        trace_state=[],
    )


def _hidden(name: str) -> bool:
    return os.environ.get(name, "").lower() == "true"


def _usage(run: Run) -> dict[str, int]:
    """The token counts of a model run, if the provider reported them."""
    try:
        usage = (run.outputs or {})["generations"][0][0]["message"]["kwargs"]["usage_metadata"]
        return {key: usage[key] for key in ("input_tokens", "output_tokens", "total_tokens")}
    except (KeyError, IndexError, TypeError):
        return {}


def _attributes(run: Run) -> list[KeyValue]:
    run_type = "llm" if run.run_type == "chat_model" else run.run_type
    metadata = run.extra.get("metadata") or {}
    # The IDs keep LangSmith's run IDs the same as LangChain's.
    values: dict[str, Any] = {
        "langsmith.span.kind": run_type,
        "langsmith.trace.name": run.name,
        "langsmith.span.id": str(run.id),
    }
    if run.parent_run_id:
        values["langsmith.span.parent_id"] = str(run.parent_run_id)
    if run.tags:
        values["langsmith.span.tags"] = ",".join(run.tags)
    for key, value in metadata.items():
        if value is not None:
            values[f"langsmith.metadata.{key}"] = (
                value if isinstance(value, (str, bool, int, float)) else _json(value))

    if operation := _OPERATIONS.get(run_type):
        values["gen_ai.operation.name"] = operation
    if provider := metadata.get("ls_provider"):
        values["gen_ai.system"] = provider
    if model := metadata.get("ls_model_name"):
        values["gen_ai.request.model"] = model
    for key, count in _usage(run).items():
        values[f"gen_ai.usage.{key}"] = count
    if run_type == "tool":
        values["gen_ai.tool.name"] = run.name

    # Inputs and outputs are JSON documents held in string attributes.
    if run.inputs and not _hidden("LANGSMITH_HIDE_INPUTS"):
        values["gen_ai.prompt"] = _json(run.inputs)
    if run.outputs and not _hidden("LANGSMITH_HIDE_OUTPUTS"):
        values["gen_ai.completion"] = _json(run.outputs)

    return [_attribute(key, value) for key, value in values.items()]


def _host_links() -> list[otel.Link]:
    """A link to the host's current span, such as the one for the HTTP request.

    A link rather than a parent: LangSmith never receives the host's span, so a
    run under it would have no parent there.
    """
    context = otel.outer_span_context()
    if not context.trace_id.strip("0"):
        return []
    return [otel.Link(span_context=context, attributes=[])]


class LangSmithTracer(BaseTracer):
    """A callback handler that reports runs through ``wasi:otel/tracing``.

    Make one for each request. A run is sent when it ends, so one that never
    ends (a cancelled request) is not sent.
    """

    # Call the hooks on the event loop, not through an executor.
    run_inline = True

    def __init__(self) -> None:
        # The format LangSmith's own tracer uses, which keeps chat messages.
        super().__init__(_schema_format="original+chat")

    def _persist_run(self, run: Run) -> None:
        pass  # each run is sent as it ends

    def _on_run_create(self, run: Run) -> None:
        otel.on_start(_span_context(run))

    def _on_run_update(self, run: Run) -> None:
        end = _datetime(run.end_time or datetime.now(UTC))
        events, status = [], otel.Status_Ok()
        if run.error:
            status = otel.Status_Error(run.error)
            events.append(otel.Event(
                name="exception", time=end,
                attributes=[_attribute("exception.message", run.error)]))
        otel.on_end(otel.SpanData(
            span_context=_span_context(run),
            parent_span_id=run.parent_run_id.hex[-16:] if run.parent_run_id else "",
            span_kind=otel.SpanKind.CLIENT if run.run_type in ("llm", "chat_model")
            else otel.SpanKind.INTERNAL,
            name=run.name,
            start_time=_datetime(run.start_time),
            end_time=end,
            attributes=_attributes(run),
            events=events,
            links=[] if run.parent_run_id else _host_links(),
            status=status,
            instrumentation_scope=_SCOPE,
            dropped_attributes=0,
            dropped_events=0,
            dropped_links=0,
        ))
