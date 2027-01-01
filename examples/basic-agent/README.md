# Basic agent

A LangChain agent (`create_agent`) without tools, served over `wasi:http` as a
WebAssembly component. Every request asks it the same question about the weather.
The agent is in [`agent.py`](agent.py) and the HTTP handler in [`app.py`](app.py).

## Prerequisites

- [`uv`](https://docs.astral.sh/uv/), recent enough to get Python 3.15
- [`wash`](https://wasmcloud.com) 2.14
- the [`gh`](https://cli.github.com) CLI, logged in, to download the
  [wheels](../../docs/WHEELS.md)
- Docker Compose, for NATS
- [Ollama](https://ollama.com), running with the model: `ollama pull qwen3:0.6b`

## Run

From the repository root, start NATS, then the example:

```sh
docker compose -f examples/docker-compose.yml up -d
cd examples/basic-agent
make run        # builds the component and serves it with `wash dev`
```

In another terminal:

```sh
curl localhost:8000
```
