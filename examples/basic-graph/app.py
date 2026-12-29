"""HTTP handler that returns the graph's reply, compiled to a WebAssembly component."""

import traceback

import componentize_py_async_support
import wit
from wit.exports.wasi.http_v0_3 import Handler, handler
from wit.imports.wasi.http_v0_3.types import Fields, Request, Response

from wasmchain.shims import wasi_asyncio, wasi_http

# Must run before graph is imported: its libraries need the patched asyncio and HTTP clients.
wasi_asyncio.install()
wasi_http.install()

from graph import ask  # noqa: E402


@handler.guest
class HttpHandler(Handler):
    async def handle(self, request: Request) -> Response:
        status = 200
        try:
            text = await ask("What's the weather in San Francisco?") + "\n"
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
