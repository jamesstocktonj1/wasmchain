# agentpy

HTTP "Hello, World!" written in Python and compiled to a WebAssembly component
with [`componentize-py`](https://github.com/bytecodealliance/componentize-py).
It exports `wasi:http/handler` (the `wasi:http/service@0.3.0` world), so
it needs a host with WASI 0.3 support, such as `wasmtime serve -Sp3`.

## Layout

- `src/agentpy/app.py`: the handler
- `wit/world.wit`: the world (`hello`, which includes `wasi:http/proxy`)
- `wit/deps/`: WASI 0.3.0 WIT packages (vendored from `WebAssembly/wasi-http`)

## Native dependencies

`make build` installs the locked dependencies for `wasm32-wasip3` into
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
make run          # needs wasmtime on PATH; then: curl localhost:8080
make bindings     # optional: typed bindings in ./bindings for editor completion
```
