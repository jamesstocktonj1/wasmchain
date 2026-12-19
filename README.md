# agentpy

HTTP "Hello, World!" written in Python and compiled to a WebAssembly component
with [`componentize-py`](https://github.com/bytecodealliance/componentize-py).
It exports `wasi:http/incoming-handler` (the `wasi:http/proxy@0.2.6` world), so
it runs on any WASI HTTP host, including wasmCloud and `wasmtime serve`.

## Layout

- `src/agentpy/app.py`: the handler
- `wit/world.wit`: the world (`hello`, which includes `wasi:http/proxy`)
- `wit/deps/`: WASI 0.2.6 WIT packages (vendored from `WebAssembly/wasi-http`)

## Native dependencies

`make build` installs the locked dependencies for `wasm32-wasi` into
`build/wasm-site`. Native wheels come from `../lanchain-python-wheels/dist`
by default; their versions must match `uv.lock`. To use a different source:

```sh
make clean
make build WHEEL_SOURCE="--extra-index-url <index-url>"
```

## Usage

```sh
uv sync
make build        # -> build/hello.wasm
make serve        # needs wasmtime on PATH; then: curl localhost:8080
make bindings     # optional: typed bindings in ./bindings for editor completion
```
