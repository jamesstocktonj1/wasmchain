# Basic graph

A one-node LangGraph graph that calls a model, served over `wasi:http` as a
WebAssembly component. It does the same job as
[`basic-agent`](../basic-agent/), built as a graph. The graph is in
[`graph.py`](graph.py) and the HTTP handler in [`app.py`](app.py).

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
cd examples/basic-graph
make run        # builds the component and serves it with `wash dev`
```

In another terminal:

```sh
curl localhost:8000
```
