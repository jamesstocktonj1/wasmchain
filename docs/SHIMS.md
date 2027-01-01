# Shims

A component has no sockets, threads or OpenSSL. `import wasmchain` patches over
the gaps, so it **must be the first import** in your entry module.

It does three things, in this order:

1. patches asyncio,
2. patches the HTTP clients,
3. preloads `langchain`, `langchain_core`, `langgraph`, `langsmith`, `httpx`,
   `httpcore` (and their `2` forks) and `opentelemetry`.

## Build time and run time

`componentize-py` runs your module's top-level code **while building** and
snapshots the result into the component. So:

- Only modules imported during the build are bundled. A module first imported
  during a request raises `ModuleNotFoundError`. For a provider SDK that imports
  lazily, preload it:

  ```python
  import wasmchain

  wasmchain.preload("langchain_anthropic", "anthropic")
  ```

  Providers aren't preloaded by default, as that would make the component too
  big to build.
- Environment variables aren't available at module level. Read them, and create
  anything that depends on them, inside your handler.
- Values computed at module level are fixed in the component. This includes the
  seed of `random`; use `secrets` for randomness that must differ.

## asyncio (`shims/wasi_asyncio.py`)

| Added | Behaviour |
|---|---|
| `run_in_executor` | runs the function inline, as there are no threads |
| `call_later`, `call_at`, `time` | timers from `wasi:clocks`, e.g. for `asyncio.sleep` |
| `call_soon` without a context | needed by `anyio` |

So a **synchronous node or tool blocks the event loop** and can't make HTTP
requests. A cancelled timer still keeps the request's task alive until it
expires.

## HTTP (`shims/wasi_http.py`)

`httpx` and `httpx2` get a transport that calls `wasi:http/client`. The host does
DNS, TLS and the request itself.

- `wasi:http` 0.3 is async only, so use `ainvoke` and `astream`. Synchronous
  `httpx` calls raise.
- `requests` calls always raise.
- Connect and read timeouts are passed to the host.
- The host manages `Host`, `Connection`, `Transfer-Encoding` and similar headers.
- Transport options passed to `httpx`, such as proxies or certificates, are
  ignored.

The module also has `write_body` and `trailers_future`, which request handlers
use to send a response.

## Native modules

| File | Replaces | Behaviour |
|---|---|---|
| `shims/_ssl.py` | CPython's `_ssl` | `ssl` imports and contexts can be configured, but wrapping a socket raises `SSLError` |
| `shims/jiter.py` | the `jiter` extension | a slower pure-Python `from_json`, used by the Anthropic and OpenAI SDKs |

`shims/` comes before the installed dependencies on the build path, so these
shadow the real modules.
