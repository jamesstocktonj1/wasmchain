"""HTTP handler that returns a LangChain agent's reply, compiled to a WebAssembly component."""

import os
import traceback

import componentize_py_async_support
import wit
from componentize_py_types import Ok

from wit.exports.wasi.http_v0_3 import Handler, handler
from wit.imports.wasi.http_v0_3.types import Fields, Request, Response

from agentpy import wasi_asyncio, wasi_http

wasi_asyncio.install()
# Must run before any client library creates an httpx/requests client.
wasi_http.install()

from langchain.agents import create_agent

# Import at build time so the provider (and its stdlib deps) is baked into the snapshot.
import langchain_google_genai  # noqa: F401, E402

from agentpy._preload import preload  # noqa: E402

preload("opentelemetry", "httpx", "httpx2", "httpcore", "httpcore2", "langchain_core", "langchain", "langchain_google_genai", "google.genai", "langgraph", "langsmith")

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
            agent = create_agent(
                model="google_genai:gemini-2.5-flash",
                # tools=[get_weather],
                system_prompt="You are a helpful assistant",
            )
            result = await agent.ainvoke(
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
