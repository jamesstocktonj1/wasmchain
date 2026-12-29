# wasmchain

Utilities for running [LangChain](https://github.com/langchain-ai/langchain) and
[LangGraph](https://github.com/langchain-ai/langgraph) in WebAssembly components.

## Layout

- `src/wasmchain/preload.py`: imports whole packages at build time
- `src/wasmchain/shims/wasi_http.py`: routes `httpx` through `wasi:http/client`
- `src/wasmchain/shims/wasi_asyncio.py`: fills the gaps in the guest's asyncio loop
- `src/wasmchain/shims/_ssl.py`, `jiter.py`: build-time stand-ins for native modules
- `src/wasmchain/wit/`: the `http-agent` world (`wasi:http/service@0.3.0`) and
  its WASI 0.3.0 dependencies

A function using the package is built with
[`componentize-py`](https://github.com/bytecodealliance/componentize-py), passing
`wit/` to `-d` and `shims/` to `-p` (see the example's Makefile). The result
needs a host with WASI 0.3 support, such as `wasmtime serve -Sp3`.

## Examples

- [`examples/basic-graph`](examples/basic-graph/): a LangGraph graph served over
  `wasi:http` as a WebAssembly component

```sh
uv sync --group examples        # optional: for editor completion
cd examples/basic-graph
make build                      # -> build/hello.wasm
make run                        # needs wasmtime on PATH; then: curl localhost:8080
```

`make build` installs the `examples` dependency group for `wasm32-wasip3`. Native
wheels come from `../lanchain-python-wheels/dist` (next to this repo) by default;
their versions must match `uv.lock`. To use a different source:

```sh
make build WHEEL_SOURCE="--extra-index-url <index-url>"
```

## Releasing

Pushing a `v*` tag builds the package and publishes it to PyPI
(`.github/workflows/publish.yml`). The tag must match the version in
`pyproject.toml`:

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
