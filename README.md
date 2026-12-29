# wasmchain

Utilities for running [LangChain](https://github.com/langchain-ai/langchain) and
[LangGraph](https://github.com/langchain-ai/langgraph) in WebAssembly components.

## Layout

- `src/wasmchain/__init__.py`: `import wasmchain` patches asyncio and HTTP, and
  preloads the framework packages
- `src/wasmchain/preload.py`: imports whole packages at build time
- `src/wasmchain/shims/wasi_http.py`: routes `httpx` through `wasi:http/client`
- `src/wasmchain/shims/wasi_asyncio.py`: fills the gaps in the guest's asyncio loop
- `src/wasmchain/shims/_ssl.py`, `jiter.py`: build-time stand-ins for native modules
- `src/wasmchain/wit/`: the `http-agent` world (`wasi:http/service@0.3.0`) and
  its WASI 0.3.0 dependencies

## CLI

`wasmchain[cli]` adds what is needed to build a function:

```sh
wasmchain build app             # -> build/app.wasm
wasmchain bindings              # typed bindings for editor completion
```

`build` installs the project's locked dependencies (or `--group <name>`) for
`wasm32-wasip3`. It needs a `uv.lock`. Say where the wasm wheels come from:

```sh
wasmchain build app --release wheels-v0.0.0   # a GitHub release of this repo
wasmchain build app --find-links dist         # a local directory
```

`--release` downloads with the [`gh`](https://cli.github.com) CLI, which must be
logged in, into `build/wheels/`; `OWNER/REPO@TAG` picks another repository.
`--extra-index-url` also works.

The component needs a host with WASI 0.3 support, such as `wasmtime`:

```sh
wasmtime serve -Scli -Sp3 -O pooling-allocator=n --env OLLAMA_BASE_URL build/app.wasm
```

## Examples

- [`examples/basic-graph`](examples/basic-graph/): a LangGraph graph served over
  `wasi:http` as a WebAssembly component
- [`examples/basic-agent`](examples/basic-agent/): the same function written as
  a LangChain agent (`create_agent`)

```sh
uv sync --group examples        # optional: for editor completion
cd examples/basic-graph        # or examples/basic-agent
make build                      # -> build/app.wasm
make run                        # then: curl localhost:8080
```

`make build` installs the `examples` dependency group for `wasm32-wasip3`. Native
wheels come from this repo's `wheels-v0.0.0` release (see [Wheels](#wheels));
their versions must match `uv.lock`. To use a different source:

```sh
make build WHEEL_SOURCE="--find-links ../../dist"   # wheels built locally
```

## Wheels

PyPI ships no `wasm32-wasip3` builds of some native packages that LangChain
needs, so they are cross-compiled here. Each `wheels/<package>/Makefile` says
what to build.

Building needs Linux, WASI SDK 35 (at `/opt/wasi-sdk`, or set
`WASI_SDK_PATH`), Rust with the `wasm32-wasip3` target, `uv`, `curl` and
`make`.

```sh
make                    # every wheel -> dist/
make PACKAGES=xxhash    # only some
make clean              # remove dist/ and the build cache
```

Run `make clean` after changing the Python or WASI SDK version.

Pushing a `wheels-v*` tag builds every package and attaches the wheels and
`SHA256SUMS` to a GitHub Release (`.github/workflows/publish-wheels.yaml`). The
workflow can also be run by hand, with the release tag as its input.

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
