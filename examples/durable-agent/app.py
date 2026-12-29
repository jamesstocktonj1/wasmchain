"""HTTP handler for a durable chat, compiled to a WebAssembly component.

``POST {"thread_id": ..., "message": ..., "request_id": ...}``. Send the same
body again if a request fails: an unfinished run resumes where it stopped.
"""

import json
import traceback

import wasmchain  # noqa: F401, I001 - sets up the guest, so it must be imported first
import componentize_py_async_support
import wit
from componentize_py_types import Err, Ok
from wit.exports.wasi.http_v0_3 import Handler, handler
from wit.imports.wasi.http_v0_3.types import Fields, Method_Post, Request, Response

from graph import graph
from wasmchain.durable import ThreadBusyError, run_turn
from wasmchain.shims import wasi_http

_MAX_BODY = 64 * 1024


async def _read_body(request: Request) -> bytes:
    done = wit.result_unit_wasi_http_v0_3_types_error_code_future(lambda: Ok(None))[1]
    stream, trailers = Request.consume_body(request, done)
    body = bytearray()
    with stream, trailers:
        while not stream.writer_dropped:
            body += await stream.read(_MAX_BODY)
            if len(body) > _MAX_BODY:
                raise ValueError("request body too large")
        result = await trailers.read()
    if isinstance(result, Err):
        raise ValueError(f"incomplete request body: {result.value!r}")
    return bytes(body)


async def _respond(request: Request) -> tuple[int, str]:
    if not isinstance(request.get_method(), Method_Post):
        return 405, "send a POST request"
    try:
        body = json.loads(await _read_body(request))
        turn = {key: body[key] for key in ("thread_id", "message", "request_id")}
        if not all(isinstance(value, str) and value for value in turn.values()):
            raise ValueError("every field must be a non-empty string")
    except (ValueError, KeyError, TypeError) as e:
        return 400, f"expected thread_id, message and request_id: {e}"
    try:
        return 200, await run_turn(graph, **turn)
    except ThreadBusyError as e:
        return 409, str(e)


@handler.guest
class HttpHandler(Handler):
    async def handle(self, request: Request) -> Response:
        try:
            status, text = await _respond(request)
        except Exception as e:
            status = 500
            try:
                text = traceback.format_exc()
            except Exception:
                # traceback's ImportError hints use importlib.resources, which fails in the guest
                text = f"{type(e).__name__}: {e}"
        body_bytes = (text + "\n").encode()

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
