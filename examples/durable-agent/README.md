# Durable agent

A chat whose progress is saved in NATS KV, so an interrupted run resumes where
it stopped. The graph in [`graph.py`](graph.py) has three steps, and the middle
one, `flaky`, fails half the time. See
[durable execution](../../docs/STORAGE.md#durable-execution).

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
cd examples/durable-agent
make run        # builds the component and serves it with `wash dev`
```

In another terminal:

```sh
curl localhost:8000 -d '{"thread_id":"t1","message":"Hello","request_id":"r1"}'
```

If the request returns a 500, send the same body again: the run resumes at the
failed step, and the message isn't added twice. Use a new `request_id` for each
new message.

To see a run survive a restart, set `STEP_DELAY` to `"30"` in
[`.wash/config.yaml`](.wash/config.yaml), stop `wash dev` during a request, start
it again and repeat the request. You get a 409 until the dead run's lease
expires, 60 seconds after its last completed step.
