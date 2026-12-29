"""HTTP handler that returns a LangGraph graph's reply, compiled to a WebAssembly component."""

import os
import traceback

import componentize_py_async_support
import wit

from wit.exports.wasi.http_v0_3 import Handler, handler
from wit.imports.wasi.http_v0_3.types import Fields, Request, Response

from wasmchain.shims import wasi_asyncio, wasi_http

wasi_asyncio.install()
# Must run before any client library creates an httpx/requests client.
wasi_http.install()

from langgraph.graph import END, START, MessagesState, StateGraph

# Import at build time so the provider (and its stdlib deps) is baked into the snapshot.
from langchain_ollama import ChatOllama  # noqa: E402

from wasmchain.preload import preload  # noqa: E402

preload("opentelemetry", "httpx", "httpx2", "httpcore", "httpcore2", "langchain_core", "langchain", "langchain_ollama", "ollama", "langgraph", "langsmith")

async def _call_model(state: MessagesState) -> dict:
    model = ChatOllama(
        model="qwen3:0.6b",
        base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
    )
    messages = [("system", "You are a helpful assistant"), *state["messages"]]
    return {"messages": [await model.ainvoke(messages)]}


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


@handler.guest
class HttpHandler(Handler):
    async def handle(self, request: Request) -> Response:
        status = 200
        try:
            result = await graph.ainvoke(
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
        tx, rx = wit.byte_stream()
        response = Response.new(headers, rx, wasi_http.trailers_future())[0]
        response.set_status_code(status)
        # The host reads the body only after getting the response, so write it afterwards.
        componentize_py_async_support.spawn(wasi_http.write_body(tx, body_bytes))
        return response
