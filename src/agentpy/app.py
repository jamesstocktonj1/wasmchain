"""HTTP handler that returns a LangGraph graph's reply, compiled to a WebAssembly component."""

import os
import traceback

from componentize_py_types import Ok

from wit.exports.wasi.http_v0_2 import incoming_handler
from wit.imports.wasi.http_v0_2.types import (
    Fields,
    IncomingRequest,
    OutgoingBody,
    OutgoingResponse,
    ResponseOutparam,
)

from agentpy import wasi_http

# Must run before any client library creates an httpx/requests client.
wasi_http.install()

from langgraph.graph import END, START, MessagesState, StateGraph

# Import at build time so the provider (and its stdlib deps) is baked into the snapshot.
from langchain_ollama import ChatOllama  # noqa: E402

from agentpy._preload import preload  # noqa: E402

preload("opentelemetry", "httpx", "httpx2", "httpcore", "httpcore2", "langchain_core", "langchain", "langchain_ollama", "ollama", "langgraph", "langsmith")

def _call_model(state: MessagesState) -> dict:
    model = ChatOllama(
        model="qwen3:0.6b",
        base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
    )
    messages = [("system", "You are a helpful assistant"), *state["messages"]]
    return {"messages": [model.invoke(messages)]}


_builder = StateGraph(MessagesState)
_builder.add_node("model", _call_model)
_builder.add_edge(START, "model")
_builder.add_edge("model", END)
graph = _builder.compile()


def _message_text(message) -> str:
    """Plain text of a chat message (content may be a str or a list of content blocks)."""
    content = message.content
    if isinstance(content, str):
        return content
    return "".join(
        b if isinstance(b, str) else b.get("text", "") for b in content
    )


@incoming_handler.guest
class IncomingHandler:
    def handle(self, request: IncomingRequest, response_out: ResponseOutparam) -> None:
        status = 200
        try:
            result = graph.invoke(
                {"messages": [{"role": "user", "content": "What's the weather in San Francisco?"}]}
            )
            text = _message_text(result["messages"][-1]) + "\n"
        except Exception as e:
            status = 500
            try:
                text = traceback.format_exc()
            except Exception:
                # traceback's ImportError hints use importlib.resources, which fails in the guest
                text = f"{type(e).__name__}: {e}\n"
        body_bytes = text.encode()

        headers = Fields.from_list(
            [
                ("content-type", b"text/plain; charset=utf-8"),
                ("content-length", str(len(body_bytes)).encode()),
            ]
        )
        response = OutgoingResponse(headers)
        response.set_status_code(status)

        body = response.body()
        ResponseOutparam.set(response_out, Ok(response))

        stream = body.write()
        for i in range(0, len(body_bytes), 4096):  # blocking-write-and-flush max is 4096
            stream.blocking_write_and_flush(body_bytes[i : i + 4096])
        stream.__exit__(None, None, None)  # drop the stream before finishing the body
        OutgoingBody.finish(body, None)
