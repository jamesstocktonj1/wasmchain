# wasmchain

Run [LangChain](https://github.com/langchain-ai/langchain) and
[LangGraph](https://github.com/langchain-ai/langgraph) agents as WebAssembly
components.

Write your agent with the libraries you already use, and build it into a single
`.wasm` file that runs sandboxed on a [wasmCloud](https://wasmcloud.com) host.

- **Your usual code.** `import wasmchain` adapts asyncio and `httpx` to the
  WebAssembly guest, so async agents and graphs work as written
  ([how](docs/SHIMS.md)).
- **One-command builds.** `wasmchain build app` installs your locked
  dependencies for WebAssembly and packages them with your code.
- **Native dependencies included.** `pydantic-core`, `cryptography` and other
  packages PyPI doesn't ship for WebAssembly are [prebuilt here](docs/WHEELS.md).
- **Durable execution.** A LangGraph checkpointer over NATS lets an interrupted
  run [resume where it stopped](docs/STORAGE.md#durable-execution).
- **Caching.** [Cache model responses and node results](docs/STORAGE.md#caching)
  in NATS, shared between requests.
- **No sockets or TLS in the guest.** Outbound HTTP goes through `wasi:http`, so
  the host makes every request.

wasmchain is pre-alpha and not yet on PyPI.

## A simple agent

An agent with one tool, served over HTTP. You need:

- [`uv`](https://docs.astral.sh/uv/) (a recent version, to get Python 3.15)
- [`wash`](https://wasmcloud.com) 2.14
- the [`gh`](https://cli.github.com) CLI, logged in, to download the wheels
- a [NATS](https://nats.io) server 2.11+ with JetStream (`nats-server -js`)
- [Ollama](https://ollama.com) with `qwen3:0.6b`

Create a project. The versions pinned here are the ones the
[`wheels-v0.0.0` release](docs/WHEELS.md) provides:

```sh
uv init --bare --python 3.15 hello && cd hello
uv add --dev "wasmchain[cli] @ git+https://github.com/jamesstocktonj1/wasmchain"
uv add langchain langchain-ollama \
  pydantic-core==2.50.5 pyyaml==6.0.4 uuid-utils==0.20.0 \
  xxhash==4.1.0 ormsgpack==1.13.1 meteorjson==3.13.0
```

`agent.py` is ordinary LangChain:

```python
import os

from langchain.agents import create_agent
from langchain_ollama import ChatOllama


def get_weather(city: str) -> str:
    """Get the weather for a city."""
    return f"It is sunny in {city}."


async def ask(question: str) -> str:
    # Build the model here: module-level code runs at build time, with no environment.
    model = ChatOllama(model="qwen3:0.6b", base_url=os.environ["OLLAMA_BASE_URL"])
    agent = create_agent(model, tools=[get_weather])
    result = await agent.ainvoke({"messages": [{"role": "user", "content": question}]})
    return result["messages"][-1].text
```

`app.py` serves it over `wasi:http`:

```python
import wasmchain  # noqa: F401, I001 - must be the first import
import componentize_py_async_support
import wit
from wit.exports.wasi.http_v0_3 import Handler, handler
from wit.imports.wasi.http_v0_3.types import Fields, Request, Response

from agent import ask
from wasmchain.shims import wasi_http


@handler.guest
class HttpHandler(Handler):
    async def handle(self, request: Request) -> Response:
        reply = await ask("What's the weather in London?")
        tx, rx = wit.byte_stream()
        response = Response.new(Fields(), rx, wasi_http.trailers_future())[0]
        # The host reads the body after it has the response, so write it in the background.
        componentize_py_async_support.spawn(wasi_http.write_body(tx, reply.encode()))
        return response
```

`.wash/config.yaml` tells the host what the component may use:

```yaml
build:
  command: uv run wasmchain build app --release wheels-v0.0.0
  component_path: build/app.wasm
dev:
  address: 127.0.0.1:8000
  environment:
    # The component is over the default limit of 1 MiB per instance.
    WASMTIME_POOLING_MAX_COMPONENT_INSTANCE_SIZE: "2097152"
  host_interfaces:
    # Every wasmchain component imports NATS, so the host must offer it.
    - namespace: wasmcloud
      package: nats
      interfaces: [kv, kv-admin, types]
      version: 0.1.4
      config:
        servers: nats://127.0.0.1:4222
        bucket-allow: wasmchain
        bucket-create-allow: wasmchain
        bucket-max-bytes: "104857600"
workload:
  environment:
    config:
      # The host's loopback; 127.0.0.1 would be the component's own.
      OLLAMA_BASE_URL: http://host.wasmcloud.internal:11434
  allowedHostLoopbackPorts:
    - 11434
```

Build and run it, then call it from another terminal:

```sh
wash dev
curl localhost:8000
```

## Documentation

- [Storage](docs/STORAGE.md): durable execution, caching and NATS setup
- [Wheels](docs/WHEELS.md): where native packages come from and how to build them
- [Shims](docs/SHIMS.md): what is patched in the guest, and what doesn't work
- [Releasing](docs/RELEASING.md): publishing a new version

More examples:

| Example | Shows |
|---|---|
| [`basic-graph`](examples/basic-graph/) | a LangGraph graph served over HTTP |
| [`basic-agent`](examples/basic-agent/) | the same function as a LangChain agent |
| [`durable-agent`](examples/durable-agent/) | a chat that resumes interrupted runs |
| [`cached-agent`](examples/cached-agent/) | cached node results and model responses |

## How to contribute

Bug reports and pull requests are welcome. Please
[open an issue](https://github.com/jamesstocktonj1/wasmchain/issues) before
starting a large change.

The repository is laid out as:

| Path | Contents |
|---|---|
| `src/wasmchain/` | the guest library: shims, NATS, durability, caches, WIT |
| `src/wasmchain_cli/` | the `wasmchain` command |
| `examples/` | example components |
| `wheels/`, `scripts/` | cross-compilation of native packages |

Set up and lint, as CI does:

```sh
uv sync --group examples       # includes the CLI and editor completion
uvx ruff@0.17.8 check src/
```

There is no test suite yet, so check a change by building and running an example
that uses it:

```sh
cd examples/basic-graph
make build                                          # -> build/app.wasm
make build WHEEL_SOURCE="--find-links ../../dist"   # with locally built wheels
```

`durable-agent` and `cached-agent` run with `make run`, after starting NATS with
`docker compose -f examples/docker-compose.yml up -d`. The `make run` targets of
the two basic examples use `wasmtime serve`, which can't run them because it
doesn't offer NATS.
