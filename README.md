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

## Getting Started

Add wasmchain to a Python 3.15 project, such as one made with
`uv init --bare --python 3.15`:

```sh
uv add --dev "wasmchain[cli] @ git+https://github.com/jamesstocktonj1/wasmchain"
```

Add the LangChain packages you use too. Some of their dependencies need
[pinned versions](docs/WHEELS.md#using-them).

Then write your agent in `app.py`:

```python
import wasmchain  # noqa: F401, I001 - must be the first import
from langchain.agents import create_agent
from langchain_ollama import ChatOllama
...


def get_weather(city: str) -> str:
    """Get the weather for a city."""
    return f"It is sunny in {city}."


async def ask(question: str) -> str:
    # Build the model here: module-level code runs at build time, with no environment.
    model = ChatOllama(
        model="qwen3:0.6b",
        base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
    )
    agent = create_agent(model, tools=[get_weather])
    result = await agent.ainvoke({"messages": [{"role": "user", "content": question}]})
    return result["messages"][-1].text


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

Build this function with:

```sh
uv run wasmchain build app --release wheels-v0.0.0
```

See [`examples/basic-agent`](examples/basic-agent/) for the full code and how to
run it.

> [!NOTE]
> Other providers, such as `langchain_anthropic` and `langchain_google_genai`
> (Google Gemini), work too, provided `import wasmchain` comes **first**.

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

Each example's README says how to run it.
