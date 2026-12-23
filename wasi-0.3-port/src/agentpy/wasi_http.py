"""Route Python HTTP clients through the ``wasi:http/client`` import.

componentize-py guests have no usable sockets, so ``httpx`` (which langchain,
google-genai, anthropic, ... are built on) is given a transport that calls the
WASI HTTP interface instead. The host performs DNS, TLS and the actual request;
that is also why ``ssl`` can be a stub (see ``shims/_ssl.py``).

``wasi:http@0.3`` is async only, so only the async clients work: use
``ainvoke``/``astream``. Synchronous httpx and requests calls raise.

Call :func:`install` once at import time to patch the clients globally.
"""

from __future__ import annotations

from typing import AsyncIterator, Optional
from urllib.parse import urlsplit

import componentize_py_async_support
import wit
from componentize_py_types import Err, Ok

from wit.imports.wasi.http_v0_3 import client
from wit.imports.wasi.http_v0_3 import types as t

_CHUNK = 64 * 1024
# Fields the host manages itself (or forbids) on outgoing requests.
_SKIP_HEADERS = {"host", "connection", "keep-alive", "proxy-connection",
                 "transfer-encoding", "upgrade", "te"}
_NS = 1_000_000_000
_SYNC_ERROR = "synchronous HTTP is not supported with wasi:http@0.3; use the async client"


def trailers_future(trailers=None):
    """A future resolving to ``trailers`` (none by default), needed to end a body."""
    return wit.result_option_wasi_http_v0_3_types_fields_wasi_http_v0_3_types_error_code_future(
        lambda: Ok(trailers))[1]


def _unit_future():
    return wit.result_unit_wasi_http_v0_3_types_error_code_future(lambda: Ok(None))[1]


async def write_body(tx, body: bytes) -> None:
    """Write ``body`` to a byte stream and close it."""
    with tx:
        await tx.write_all(body)


class WasiHttpError(Exception):
    """A failure reported by wasi:http. ``code`` is the ``error-code`` variant."""

    def __init__(self, code, phase: str = "request"):
        self.code = code
        self.phase = phase
        super().__init__(f"wasi:http {phase} error: {code!r}")


def _method(name: str) -> t.Method:
    name = name.upper()
    known = {"GET": t.Method_Get, "HEAD": t.Method_Head, "POST": t.Method_Post,
             "PUT": t.Method_Put, "DELETE": t.Method_Delete, "CONNECT": t.Method_Connect,
             "OPTIONS": t.Method_Options, "TRACE": t.Method_Trace, "PATCH": t.Method_Patch}
    return known[name]() if name in known else t.Method_Other(name)


class WasiResponse:
    """Status, headers and a lazily-read body for one wasi:http response."""

    def __init__(self, response: t.Response):
        self.status: int = response.get_status_code()
        self.headers: list[tuple[str, bytes]] = response.get_headers().copy_all()
        self._stream, self._trailers = t.Response.consume_body(response, _unit_future())

    async def iter_bytes(self) -> AsyncIterator[bytes]:
        try:
            while self._stream is not None and not self._stream.writer_dropped:
                chunk = await self._stream.read(_CHUNK)
                if chunk:
                    yield chunk
            if self._trailers is not None:
                # Only now is it known whether the whole body arrived.
                trailers, self._trailers = self._trailers, None
                result = await trailers.read()
                if isinstance(result, Err):
                    raise WasiHttpError(result.value, "response body")
        finally:
            self.close()

    def close(self) -> None:
        if self._stream is not None:
            self._stream.__exit__(None, None, None)
            self._stream = None


async def send(method: str, url: str, headers, body: bytes = b"", *,
               connect_timeout: Optional[float] = None,
               read_timeout: Optional[float] = None) -> WasiResponse:
    """Perform one request over wasi:http and return once headers have arrived."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise WasiHttpError(f"unsupported scheme {parts.scheme!r}")

    norm = []
    for k, v in headers:
        k = k.decode("latin-1") if isinstance(k, bytes) else k
        if k.lower() not in _SKIP_HEADERS:
            norm.append((k, v if isinstance(v, bytes) else str(v).encode("latin-1")))

    options = None
    if connect_timeout is not None or read_timeout is not None:
        options = t.RequestOptions()
        if connect_timeout is not None:
            options.set_connect_timeout(int(connect_timeout * _NS))
        if read_timeout is not None:
            options.set_first_byte_timeout(int(read_timeout * _NS))
            options.set_between_bytes_timeout(int(read_timeout * _NS))

    tx, rx = wit.byte_stream() if body else (None, None)
    request = t.Request.new(t.Fields.from_list(norm), rx, trailers_future(), options)[0]
    request.set_method(_method(method))
    request.set_scheme(t.Scheme_Https() if parts.scheme == "https" else t.Scheme_Http())
    request.set_authority(parts.netloc.rpartition("@")[2])
    path = parts.path or "/"
    request.set_path_with_query(path + ("?" + parts.query if parts.query else ""))

    if tx is not None:
        # The host reads the body while send() is pending, so write concurrently.
        componentize_py_async_support.spawn(write_body(tx, body))
    try:
        return WasiResponse(await client.send(request))
    except Err as e:
        raise WasiHttpError(e.value) from None


# --------------------------------------------------------------------- httpx

def _timeouts(extensions):
    to = extensions.get("timeout") or {}
    return to.get("connect"), to.get("read")


def _install_httpx(name: str = "httpx") -> None:
    """Patch ``httpx`` (or its API-compatible fork ``httpx2``, used by anthropic 2.x)."""
    import importlib

    try:
        httpx = importlib.import_module(name)
    except ImportError:
        return
    client_mod = importlib.import_module(name + "._client")

    def translate(exc: WasiHttpError) -> Exception:
        name = type(exc.code).__name__
        if "Timeout" in name:
            return httpx.TimeoutException(str(exc))
        if name.startswith(("ErrorCode_Connection", "ErrorCode_Destination", "ErrorCode_Dns", "ErrorCode_Tls")):
            return httpx.ConnectError(str(exc))
        return httpx.TransportError(str(exc))

    class _AsyncStream(httpx.AsyncByteStream):
        def __init__(self, resp: WasiResponse):
            self._resp = resp

        async def __aiter__(self):
            try:
                async for chunk in self._resp.iter_bytes():
                    yield chunk
            except WasiHttpError as e:
                raise translate(e) from None

        async def aclose(self):
            self._resp.close()

    class WasiTransport(httpx.BaseTransport):
        def __init__(self, *args, **kwargs):  # accepts HTTPTransport's kwargs
            pass

        def handle_request(self, request: httpx.Request) -> httpx.Response:
            raise httpx.TransportError(_SYNC_ERROR)

    class AsyncWasiTransport(httpx.AsyncBaseTransport):
        def __init__(self, *args, **kwargs):
            pass

        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            body = await request.aread()
            ct, rt = _timeouts(request.extensions)
            try:
                resp = await send(request.method, str(request.url), request.headers.raw, body,
                                  connect_timeout=ct, read_timeout=rt)
            except WasiHttpError as e:
                raise translate(e) from None
            return httpx.Response(resp.status, headers=resp.headers, stream=_AsyncStream(resp),
                                  extensions={"http_version": b"HTTP/1.1"})

    for mod in (httpx, client_mod):
        mod.HTTPTransport = WasiTransport
        mod.AsyncHTTPTransport = AsyncWasiTransport


# ------------------------------------------------------------------ requests

def _install_requests() -> None:
    try:
        import requests
        from requests.adapters import HTTPAdapter
    except ImportError:
        return

    def send_sync(self, request, *args, **kwargs):
        raise requests.exceptions.ConnectionError(_SYNC_ERROR, request=request)

    HTTPAdapter.send = send_sync


def install() -> None:
    """Patch httpx and httpx2 to use wasi:http, and make requests fail clearly."""
    _install_httpx("httpx")
    _install_httpx("httpx2")
    _install_requests()
