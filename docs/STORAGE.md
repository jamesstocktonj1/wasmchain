# Storage: durable execution and caching

wasmchain keeps checkpoints and cached results in
[NATS KV](https://docs.nats.io/nats-concepts/jetstream/key-value-store), reached
through the host's `wasmcloud:nats/kv@0.1.4` interface.

| Class | Stores | Used by |
|---|---|---|
| `wasmchain.durable.WasmNatsSaver` | LangGraph checkpoints | `compile(checkpointer=...)` |
| `wasmchain.cache.WasmNatsCache` | model responses | a model's `cache=` |
| `wasmchain.cache.WasmNatsNodeCache` | node results | `compile(cache=...)` |

Only the async methods work (`ainvoke`, `aget_state`, ...). Import `wasmchain`
before any of these. A failed NATS operation raises `NatsError`.

## Setup

You need a NATS server 2.11 or newer with JetStream (for per-key TTLs), and a
host that offers `wasmcloud:nats@0.1.4`. In `.wash/config.yaml`:

```yaml
dev:
  host_interfaces:
    - namespace: wasmcloud
      package: nats
      interfaces: [kv, kv-admin, types]
      version: 0.1.4
      config:
        servers: nats://127.0.0.1:4222
        bucket-allow: wasmchain           # buckets the component may open
        bucket-create-allow: wasmchain    # buckets it may create
        bucket-max-bytes: "104857600"     # required with bucket-create-allow
```

Every wasmchain component imports NATS, even if it stores nothing.

The bucket (`wasmchain` by default) is created if it is missing. A bucket you
create yourself must allow per-message TTLs. TTLs are whole seconds, at least
one.

All three classes take `bucket` and `prefix` arguments, so several applications
can share a server or a bucket.

For local development, `examples/docker-compose.yml` runs a server:

```sh
docker compose -f examples/docker-compose.yml up -d
```

## Durable execution

`WasmNatsSaver` saves a graph's state as it runs, so a later request can resume a
run that failed or whose host stopped.

```python
from wasmchain.durable import ThreadBusyError, WasmNatsSaver, run_turn

# builder: a StateGraph whose state has `messages`
graph = builder.compile(checkpointer=WasmNatsSaver(ttl=24 * 60 * 60))

# in the request handler
try:
    reply = await run_turn(graph, thread_id="t1", message="Hello", request_id="r1")
except ThreadBusyError:
    ...  # another run holds this thread; answer 409
```

`run_turn` makes a chat request safe to retry:

- An unfinished run on the thread is finished first.
- Sending the same `request_id` again returns that turn's reply, without adding
  the message twice.
- Each step is saved before the next one starts.
- Only one run per thread is allowed at a time, held by a lease.

The lease is renewed after each step. If a run dies, the thread stays busy until
the lease expires: 60 seconds by default (`lease_ttl`). Raise it if a single
step can take longer. To use the lease without `run_turn`, see
`WasmNatsSaver.thread_lease`.

### Limits

- Nothing restarts a crashed run until a client calls again.
- An interrupted step runs again, so tools with side effects must be idempotent.
- A checkpoint holds the full state and must fit in one NATS message (1 MiB by
  default), so long threads eventually outgrow it.
- `ttl` expires checkpoints, so a thread idle for longer is forgotten. Without
  it they are kept until `adelete_thread`.

### Try it

[`examples/durable-agent`](../examples/durable-agent/) needs `wash` 2.14, Docker
Compose and Ollama with `qwen3:0.6b`.

```sh
docker compose -f examples/docker-compose.yml up -d
cd examples/durable-agent
make run
curl localhost:8000 -d '{"thread_id":"t1","message":"Hello","request_id":"r1"}'
```

Its `flaky` step fails half the time, so some requests return a 500. Send the
same body again and the run resumes at that step.

To see a run survive a restart, set `STEP_DELAY` to `"30"` in
`.wash/config.yaml`, stop `wash dev` during a request, start it again and repeat
the request. You get a 409 until the dead run's lease expires.

## Caching

```python
from langgraph.types import CachePolicy
from wasmchain.cache import WasmNatsCache, WasmNatsNodeCache

model = ChatOllama(model="qwen3:0.6b", cache=WasmNatsCache(ttl=60))   # model responses

builder.add_node("research", research, cache_policy=CachePolicy(ttl=60))
graph = builder.compile(cache=WasmNatsNodeCache())                    # node results
```

**Model responses** are reused when the messages and the model's settings are
identical. `ttl` on the cache sets how long they are kept (forever if unset).
Streaming calls (`astream`) bypass the cache.

**Node results** are only cached for nodes with a `CachePolicy`. Its `ttl` sets
when results expire, and its `key_func` which inputs count as the same.

Clear a cache with `aclear()`. A NATS failure raises `NatsError`; it is not
treated as a cache miss.

To try both, run [`examples/cached-agent`](../examples/cached-agent/) as above
and ask the same question twice:

```sh
curl localhost:8000 -d 'What is the capital of France?'
```

## Custom types

Only known types are deserialized, so whoever can write to the bucket can't make
the component construct arbitrary objects. If your graph state or node results
hold your own types, list them:

```python
WasmNatsSaver(allowed_types=[MyType])
WasmNatsNodeCache(allowed_types=[MyType])
```
