"""Run one chat turn so that retrying the request is safe."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph

from wasmchain.durable.lease import NatsLease


async def _advance(graph: CompiledStateGraph, value: Any, config: dict, lease: NatsLease) -> None:
    # "sync" saves each step before the next one starts.
    async for _ in graph.astream(value, config, durability="sync"):
        await lease.acquire()


def _reply(messages: list[AnyMessage], request_id: str) -> str | None:
    """The last answer to the message ``request_id``, or None if it was never sent."""
    for position, message in enumerate(messages):
        if message.id == request_id:
            break
    else:
        return None
    reply = ""
    for message in messages[position + 1:]:
        if isinstance(message, HumanMessage):
            break
        if isinstance(message, AIMessage):
            reply = str(message.text)
    return reply


async def run_turn(graph: CompiledStateGraph, *, thread_id: str, message: str,
                   request_id: str, lease_ttl: int = 60) -> str:
    """Send ``message`` to the thread and return the reply.

    ``graph`` must keep its conversation in ``messages`` and use a
    :class:`~wasmchain.durable.WasmNatsSaver`, which also provides the lease.
    A run that stopped midway is finished first. Sending the same ``request_id``
    again returns that turn's reply without adding the message twice.

    A step that was interrupted runs again, so tools with side effects must be
    idempotent. Raises :class:`~wasmchain.durable.ThreadBusyError` if the thread
    already has a run in progress.
    """
    config = {"configurable": {"thread_id": thread_id}}
    async with graph.checkpointer.thread_lease(thread_id, lease_ttl) as lease:
        state = await graph.aget_state(config)
        if state.next:
            await _advance(graph, None, config, lease)
            state = await graph.aget_state(config)

        reply = _reply(state.values.get("messages", []), request_id)
        if reply is None:
            turn = {"messages": [HumanMessage(message, id=request_id)]}
            await _advance(graph, turn, config, lease)
            state = await graph.aget_state(config)
            reply = _reply(state.values["messages"], request_id)
        return reply
