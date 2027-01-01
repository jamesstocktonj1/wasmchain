# Wheels

PyPI ships no `wasm32-wasip3` builds of some native packages that LangChain
needs, so they are cross-compiled here and attached to GitHub releases.

The approach to cross-compiling them was inspired by
[partite-ai/particle-python-wheels](https://github.com/partite-ai/particle-python-wheels),
itself a fork of [dicej/wasi-wheels](https://github.com/dicej/wasi-wheels).

| Package | Version in `wheels-v0.0.0` |
|---|---|
| `cryptography` | 51.0.1 |
| `meteorjson` | 3.13.0 |
| `ormsgpack` | 1.13.1 |
| `pydantic-core` | 2.50.5 |
| `pyyaml` | 6.0.4 |
| `uuid-utils` | 0.20.0 |
| `xxhash` | 4.1.0 |

## Using them

`wasmchain build` installs the exact versions in your `uv.lock`, so **those must
match the wheels**. A fresh lock may pick a newer release that has no wasm wheel,
and the build then fails with no matching distribution. Pin the versions above
for the packages your project depends on, directly or indirectly:

```sh
uv add pydantic-core==2.50.5 pyyaml==6.0.4 uuid-utils==0.20.0 \
  xxhash==4.1.0 ormsgpack==1.13.1 meteorjson==3.13.0
```

Then tell the build where the wheels are:

```sh
wasmchain build app --release wheels-v0.0.0     # a GitHub release of this repo
wasmchain build app --release OWNER/REPO@TAG    # a release of another repo
wasmchain build app --find-links dist           # a local directory or URL
wasmchain build app --extra-index-url URL       # a package index
```

`--release` downloads with the [`gh`](https://cli.github.com) CLI, which must be
logged in, into `build/wheels/`. A release already downloaded is reused.

By default the build installs the project's dependencies, without development
groups. `--group <name>` installs one dependency group instead.

Three packages are never installed into the component: `jiter` (replaced by a
[shim](SHIMS.md)), `zstandard` and `cffi` (no wasm wheel).

## Building them

Building needs Linux, [WASI SDK](https://github.com/WebAssembly/wasi-sdk) 35 (at
`/opt/wasi-sdk`, or set `WASI_SDK_PATH`), Rust with the `wasm32-wasip3` target,
`uv`, `curl` and `make`.

```sh
make                    # every wheel -> dist/
make PACKAGES=xxhash    # only some
make clean              # remove dist/ and the build cache
```

Run `make clean` after changing the Python or WASI SDK version. A full build
ends by checking each wheel's ABI tag, library dependencies and license files
(`scripts/check-wheel-abi.py`).

Each `wheels/<package>/Makefile` says what to build. Rust packages use
`wheels/rust.mk` and C extensions `wheels/c.mk`.

## Adding or updating a package

1. Add or edit `wheels/<package>/Makefile`, with the version, sdist URL and
   SHA256. Put any patches in `wheels/<package>/patches-<name>/`.
2. For a new package, add it to `PACKAGES` in the root `Makefile` and to the
   matrix in `.github/workflows/publish-wheels.yaml`.
3. Run `uv lock` so that `uv.lock` has the same version.
4. Publish a release (below), then update `WHEEL_SOURCE` in the example
   Makefiles, and the versions in this file and the README.

## Publishing

Pushing a `wheels-v*` tag builds every package and attaches the wheels and
`SHA256SUMS` to a GitHub release. The workflow can also be run by hand, with the
release tag as its input:

```sh
gh workflow run publish-wheels.yaml -f tag=wheels-v0.1.0
```
