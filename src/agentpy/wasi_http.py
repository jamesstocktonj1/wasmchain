"""Route Python HTTP clients through the ``wasi:http/outgoing-handler`` import.

componentize-py guests have no usable sockets, so ``httpx`` and ``requests``
(which langchain, openai, anthropic, langsmith, ... are built on) are given
transports that call the WASI HTTP interface instead. The host performs DNS,
TLS and the actual request; that is also why ``ssl`` can be a stub
(see ``shims/_ssl.py``).

Call :func:`install` once at import time to patch the clients globally.
"""

from __future__ import annotations

from typing import Iterator, Optional
from urllib.parse import urlsplit

from componentize_py_types import Err, Ok

from wit.imports.wasi.http_v0_2 import outgoing_handler
from wit.imports.wasi.http_v0_2 import types as t
from wit.imports.wasi.io_v0_2.streams import StreamError_Closed

_MAX_WRITE = 4096  # blocking-write-and-flush limit
_READ_SIZE = 64 * 1024
# Fields the host manages itself (or forbids) on outgoing requests.
_SKIP_HEADERS = {"host", "connection", "keep-alive", "proxy-connection",
                 "transfer-encoding", "upgrade", "te"}
_NS = 1_000_000_000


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

    def __init__(self, response: t.IncomingResponse):
        self.status: int = response.status()
        hdrs = response.headers()
        self.headers: list[tuple[str, bytes]] = hdrs.entries()
        hdrs.__exit__(None, None, None)
        self._response = response
        self._body: Optional[t.IncomingBody] = response.consume()
        self._stream = self._body.stream()

    def iter_bytes(self) -> Iterator[bytes]:
        try:
            while self._stream is not None:
                try:
                    chunk = self._stream.blocking_read(_READ_SIZE)
                except Err as e:
                    if isinstance(e.value, StreamError_Closed):
                        return
                    raise WasiHttpError(e.value, "response body") from None
                if chunk:
                    yield chunk
        finally:
            self.close()

    def close(self) -> None:
        if self._stream is not None:
            self._stream.__exit__(None, None, None)
            self._stream = None
        if self._body is not None:
            # Dropping the stream first is required before finishing the body.
            t.IncomingBody.finish(self._body).__exit__(None, None, None)
            self._body = None
        if self._response is not None:
            self._response.__exit__(None, None, None)
            self._response = None


def send(method: str, url: str, headers, body: bytes = b"", *,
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
    fields = t.Fields.from_list(norm)
    request = t.OutgoingRequest(fields)
    request.set_method(_method(method))
    request.set_scheme(t.Scheme_Https() if parts.scheme == "https" else t.Scheme_Http())
    request.set_authority(parts.netloc.rpartition("@")[2])
    path = parts.path or "/"
    request.set_path_with_query(path + ("?" + parts.query if parts.query else ""))

    options = None
    if connect_timeout is not None or read_timeout is not None:
        options = t.RequestOptions()
        if connect_timeout is not None:
            options.set_connect_timeout(int(connect_timeout * _NS))
        if read_timeout is not None:
            options.set_first_byte_timeout(int(read_timeout * _NS))
            options.set_between_bytes_timeout(int(read_timeout * _NS))

    out_body = request.body()
    try:
        future = outgoing_handler.handle(request, options)
    except Err as e:
        raise WasiHttpError(e.value) from None

    if body:
        stream = out_body.write()
        for i in range(0, len(body), _MAX_WRITE):
            stream.blocking_write_and_flush(body[i:i + _MAX_WRITE])
        stream.__exit__(None, None, None)  # drop before finishing the body
    else:
        out_body.write().__exit__(None, None, None)
    t.OutgoingBody.finish(out_body, None)

    pollable = future.subscribe()
    try:
        while True:
            result = future.get()
            if result is not None:
                break
            pollable.block()
    finally:
        pollable.__exit__(None, None, None)
    # result: Ok(Ok(response)) | Ok(Err(error-code)) | Err(None)
    if isinstance(result, Err):
        raise WasiHttpError("response already consumed")
    inner = result.value
    if isinstance(inner, Err):
        raise WasiHttpError(inner.value)
    return WasiResponse(inner.value)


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

    class _Stream(httpx.SyncByteStream):
        def __init__(self, resp: WasiResponse):
            self._resp = resp

        def __iter__(self):
            try:
                yield from self._resp.iter_bytes()
            except WasiHttpError as e:
                raise translate(e) from None

        def close(self):
            self._resp.close()

    class _AsyncStream(httpx.AsyncByteStream):
        # wasi:http p2 calls block the (single) guest thread, so the "async"
        # transport simply performs the same blocking calls.
        def __init__(self, resp: WasiResponse):
            self._resp = resp

        async def __aiter__(self):
            try:
                for chunk in self._resp.iter_bytes():
                    yield chunk
            except WasiHttpError as e:
                raise translate(e) from None

        async def aclose(self):
            self._resp.close()

    def do_send(request: httpx.Request) -> WasiResponse:
        ct, rt = _timeouts(request.extensions)
        try:
            return send(request.method, str(request.url), request.headers.raw,
                        request.read(),
                        connect_timeout=ct, read_timeout=rt)
        except WasiHttpError as e:
            raise translate(e) from None

    def build(resp: WasiResponse, stream) -> httpx.Response:
        return httpx.Response(resp.status, headers=resp.headers, stream=stream,
                              extensions={"http_version": b"HTTP/1.1"})

    class WasiTransport(httpx.BaseTransport):
        def __init__(self, *args, **kwargs):  # accepts HTTPTransport's kwargs
            pass

        def handle_request(self, request: httpx.Request) -> httpx.Response:
            resp = do_send(request)
            return build(resp, _Stream(resp))

    class AsyncWasiTransport(httpx.AsyncBaseTransport):
        def __init__(self, *args, **kwargs):
            pass

        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            body = await request.aread()
            ct, rt = _timeouts(request.extensions)
            try:
                resp = send(request.method, str(request.url), request.headers.raw, body,
                            connect_timeout=ct, read_timeout=rt)
            except WasiHttpError as e:
                raise translate(e) from None
            return build(resp, _AsyncStream(resp))

    for mod in (httpx, client_mod):
        mod.HTTPTransport = WasiTransport
        mod.AsyncHTTPTransport = AsyncWasiTransport


# ------------------------------------------------------------------ requests

def _install_requests() -> None:
    try:
        import requests
        from requests.adapters import HTTPAdapter
        from requests.exceptions import ConnectionError as ReqConnectionError, Timeout
        from requests.models import Response
        from requests.structures import CaseInsensitiveDict
        import io
    except ImportError:
        return

    class _Raw(io.RawIOBase):
        def __init__(self, resp: WasiResponse):
            self._it = resp.iter_bytes()
            self._resp = resp
            self._buf = b""

        def readable(self):
            return True

        def readinto(self, b):
            if not self._buf:
                self._buf = next(self._it, b"")
            n = min(len(b), len(self._buf))
            b[:n] = self._buf[:n]
            self._buf = self._buf[n:]
            return n

        def close(self):
            self._resp.close()
            super().close()

    class WasiAdapter(HTTPAdapter):
        def send(self, request, stream=False, timeout=None, verify=True, cert=None, proxies=None):
            ct = rt = None
            if isinstance(timeout, tuple):
                ct, rt = timeout
            elif timeout is not None:
                ct = rt = timeout
            body = request.body or b""
            if isinstance(body, str):
                body = body.encode()
            elif not isinstance(body, bytes):
                body = b"".join(body)
            try:
                resp = send(request.method, request.url, list(request.headers.items()), body,
                            connect_timeout=ct, read_timeout=rt)
            except WasiHttpError as e:
                name = type(e.code).__name__
                if "Timeout" in name:
                    raise Timeout(str(e), request=request) from None
                raise ReqConnectionError(str(e), request=request) from None
            r = Response()
            r.status_code = resp.status
            r.headers = CaseInsensitiveDict((k, v.decode("latin-1")) for k, v in resp.headers)
            r.raw = io.BufferedReader(_Raw(resp))
            r.url = request.url
            r.request = request
            r.reason = ""
            r.encoding = requests.utils.get_encoding_from_headers(r.headers)
            if not stream:
                r.content  # noqa: B018 - read eagerly so the body is released
            return r

    adapter_factory = WasiAdapter
    orig_init = requests.Session.__init__

    def init(self, *a, **k):
        orig_init(self, *a, **k)
        self.mount("https://", adapter_factory())
        self.mount("http://", adapter_factory())

    requests.Session.__init__ = init


def install() -> None:
    """Patch httpx, httpx2 and requests (if present) to use wasi:http."""
    _install_httpx("httpx")
    _install_httpx("httpx2")
    _install_requests()
