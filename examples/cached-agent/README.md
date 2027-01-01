# Cached agent

A two-step graph that shows both caches: LangGraph caches the result of the slow
`research` node, and LangChain caches the model's responses, both in NATS KV.
The graph is in [`graph.py`](graph.py). See
[caching](../../docs/STORAGE.md#caching).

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
cd examples/cached-agent
make run        # builds the component and serves it with `wash dev`
```

In another terminal:

```sh
curl localhost:8000 -d 'What is the capital of France?'
```

Send it twice. The first time, the log shows `step: research` and
`step: answer`. The second time it shows only `step: answer`: the `research`
result is cached, and `answer` runs again but gets the model's response from the
cache. Entries expire after 60 seconds.
