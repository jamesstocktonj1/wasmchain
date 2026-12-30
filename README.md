# wasmchain

Utilities for running [LangChain](https://github.com/langchain-ai/langchain) and
[LangGraph](https://github.com/langchain-ai/langgraph) in WebAssembly components.

## Layout

- `src/wasmchain/__init__.py`: `import wasmchain` patches asyncio and HTTP, and
  preloads the framework packages
- `src/wasmchain/preload.py`: imports whole packages at build time
- `src/wasmchain/shims/wasi_http.py`: routes `httpx` through `wasi:http/client`
- `src/wasmchain/shims/wasi_asyncio.py`: fills the gaps in the guest's asyncio loop
- `src/wasmchain/shims/_ssl.py`, `jiter.py`: build-time stand-ins for native modules
- `src/wasmchain/nats.py`: a wrapper around `wasmcloud:nats/kv@0.1.4`
- `src/wasmchain/durable/`: a LangGraph checkpointer over NATS KV
- `src/wasmchain/cache/`: LangChain and LangGraph caches over NATS KV
- `src/wasmchain/tracing.py`: sends LangChain runs to LangSmith over `wasi:otel`
- `src/wasmchain/wit/`: the `wasmchain` world (`wasi:http/service@0.3.0`,
  `wasmcloud:nats/kv` and `kv-admin@0.1.4`, and `wasi:otel/tracing@0.2.0-rc.2`)
  and its dependencies

## CLI

`wasmchain[cli]` adds what is needed to build a function:

```sh
wasmchain build app             # -> build/app.wasm
wasmchain bindings              # typed bindings for editor completion
```

`build` installs the project's locked dependencies (or `--group <name>`) for
`wasm32-wasip3`. It needs a `uv.lock`. Say where the wasm wheels come from:

```sh
wasmchain build app --release wheels-v0.0.0   # a GitHub release of this repo
wasmchain build app --find-links dist         # a local directory
```

`--release` downloads with the [`gh`](https://cli.github.com) CLI, which must be
logged in, into `build/wheels/`; `OWNER/REPO@TAG` picks another repository.
`--extra-index-url` also works.

The component needs a host with WASI 0.3, `wasmcloud:nats@0.1.4` and
`wasi:otel@0.2.0-rc.2`, such as wasmCloud (`wash dev`). Every component imports
NATS and `wasi:otel`, even if it does not use them, so `wasmtime serve` cannot
run one and a host must offer both (see the examples' `.wash/config.yaml`).

## Examples

- [`examples/basic-graph`](examples/basic-graph/): a LangGraph graph served over
  `wasi:http` as a WebAssembly component
- [`examples/basic-agent`](examples/basic-agent/): the same function written as
  a LangChain agent (`create_agent`)
- [`examples/durable-agent`](examples/durable-agent/): a chat whose progress is
  saved in NATS KV, so an interrupted run resumes (see
  [Durable execution](#durable-execution))
- [`examples/cached-agent`](examples/cached-agent/): a graph whose node results
  and model responses are cached (see [Caching](#caching))

```sh
uv sync --group examples        # optional: for editor completion
cd examples/basic-graph        # or examples/basic-agent
make build                      # -> build/app.wasm
```

`basic-graph` runs with `make run`, like the NATS examples, and is traced (see
[Tracing](#tracing)). The `make run` target of `basic-agent` uses `wasmtime
serve`, which no longer works (see [CLI](#cli)).

`make build` installs the `examples` dependency group for `wasm32-wasip3`. Native
wheels come from this repo's `wheels-v0.0.0` release (see [Wheels](#wheels));
their versions must match `uv.lock`. To use a different source:

```sh
make build WHEEL_SOURCE="--find-links ../../dist"   # wheels built locally
```

## Durable execution

Needs [`wash`](https://wasmcloud.com) 2.14, Docker Compose and an Ollama server
with `qwen3:0.6b`.

```sh
docker compose -f examples/docker-compose.yml up -d    # NATS, for both examples
cd examples/durable-agent
make run
curl localhost:8000 -d '{"thread_id":"t1","message":"Hello","request_id":"r1"}'
```

The graph's `flaky` step fails half the time, so some requests return a 500.
Send the same body again if a request fails: an unfinished run resumes at the
step it stopped in, and the message is not added twice. To try it, set
`STEP_DELAY` to `"30"` in `.wash/config.yaml`, stop `wash dev` during a request,
start it again and repeat the request. The thread stays busy (409) until the
dead run's lease expires, 60 seconds after its last completed step.

- `WasmNatsSaver(ttl=...)` forgets checkpoints after that many seconds. The
  example keeps them for a day.
- A checkpoint must fit in one NATS message (1 MiB by default).
- Nothing restarts a crashed run until a client calls again.
- An interrupted step runs again, so tools with side effects must be idempotent.
- Each checkpoint holds the full state, so long threads grow quickly.

## Caching

```python
from wasmchain.cache import WasmNatsCache, WasmNatsNodeCache

model = ChatOllama(model="qwen3:0.6b", cache=WasmNatsCache(ttl=60))  # model responses
graph = builder.compile(cache=WasmNatsNodeCache())                   # node results
```

A node is only cached if it has a `CachePolicy`, whose `ttl` sets when its
results expire. To try both, with `wash` 2.14, Docker Compose and an Ollama
server with `qwen3:0.6b`:

```sh
docker compose -f examples/docker-compose.yml up -d    # if not already running
cd examples/cached-agent
make run
curl localhost:8000 -d 'What is the capital of France?'   # ask it twice
```

- Use the async methods (`ainvoke`); `astream` on a model bypasses the cache.
- Both take `bucket` and `prefix`.
- A failed operation raises `NatsError`; it is not treated as a cache miss.

## Tracing

`LangSmithTracer` turns each run (graph, node, model and tool call) into a span
with the attributes LangSmith's OpenTelemetry ingestion reads:

```python
from wasmchain.tracing import LangSmithTracer

await graph.ainvoke(state, config={"callbacks": [LangSmithTracer()]})
```

The spans leave the component through `wasi:otel`, and the host exports them
over OTLP. wasmCloud cannot add headers to that export, so an OpenTelemetry
Collector adds the LangSmith API key and forwards the runs
([`examples/otel-collector.yaml`](examples/otel-collector.yaml)). The component
never sees the key. To try it, with `wash` 2.14, Docker Compose and an Ollama
server with `qwen3:0.6b`:

```sh
export LANGSMITH_API_KEY=...            # LANGSMITH_PROJECT defaults to wasmchain
docker compose -f examples/docker-compose.yml --profile tracing up -d
cd examples/basic-graph
make run
curl localhost:8000
```

- A host needs `dev.wasi_otel: true` to offer `wasi:otel`, and
  `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` to export anything.
- Inputs and outputs are sent in full. `LANGSMITH_HIDE_INPUTS=true` and
  `LANGSMITH_HIDE_OUTPUTS=true`, set for the component, leave them out.
- Leave `LANGSMITH_TRACING` unset: the `langsmith` client's own tracer needs
  threads.
- A run is sent when it ends, so one cut off mid-request never shows up.

## NATS

The NATS classes need a server 2.11 or newer with JetStream, for per-key TTLs.
They create their bucket (`wasmchain` by default) if it is missing, so the
binding needs it in `bucket-allow` and `bucket-create-allow`. A bucket you create
yourself must allow per-message TTLs. TTLs are whole seconds, at least one.

## Wheels

PyPI ships no `wasm32-wasip3` builds of some native packages that LangChain
needs, so they are cross-compiled here. Each `wheels/<package>/Makefile` says
what to build.

Building needs Linux, WASI SDK 35 (at `/opt/wasi-sdk`, or set
`WASI_SDK_PATH`), Rust with the `wasm32-wasip3` target, `uv`, `curl` and
`make`.

```sh
make                    # every wheel -> dist/
make PACKAGES=xxhash    # only some
make clean              # remove dist/ and the build cache
```

Run `make clean` after changing the Python or WASI SDK version.

Pushing a `wheels-v*` tag builds every package and attaches the wheels and
`SHA256SUMS` to a GitHub Release (`.github/workflows/publish-wheels.yaml`). The
workflow can also be run by hand, with the release tag as its input.

## Releasing

PyPI publishing is off for now: `uv publish` is commented out in the workflow.

Pushing a `v*` tag builds the package and publishes it to PyPI
(`.github/workflows/publish.yml`). The tag must match the version in
`pyproject.toml`. It then creates a GitHub Release with each example built as
`<example>.wasm`, and pushes each to
`ghcr.io/jamesstocktonj1/wasmchain/<example>:<tag>`; add new examples to the
`build-examples` matrix.

```sh
uv version --bump patch   # or set it by hand, then commit
git tag v0.1.1
git push origin main v0.1.1
```

Publishing uses [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/),
so no token is stored. Before the first release, add a (pending) publisher on PyPI:

| Field       | Value             |
|-------------|-------------------|
| Project     | `wasmchain`       |
| Owner       | `jamesstocktonj1` |
| Repository  | `wasmchain`       |
| Workflow    | `publish.yml`     |
| Environment | `pypi`            |
