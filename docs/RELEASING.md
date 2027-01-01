# Releasing

PyPI publishing is off for now: `uv publish` is commented out in the workflow.
Wheels are released separately (see [Wheels](WHEELS.md#publishing)).

Pushing a `v*` tag runs `.github/workflows/publish.yml`, which:

- checks the tag matches the version in `pyproject.toml`,
- builds the package (and will publish it to PyPI once enabled),
- builds each example as `<example>.wasm` and pushes it to
  `ghcr.io/jamesstocktonj1/wasmchain/<example>:<tag>`,
- creates a GitHub release with those components.

Add new examples to the `build-examples` matrix.

```sh
uv version --bump patch   # or set it by hand, then commit
git tag v0.1.1
git push origin main v0.1.1
```

## PyPI setup

Publishing uses [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/),
so no token is stored. Before the first release, add a (pending) publisher on
PyPI:

| Field       | Value             |
|-------------|-------------------|
| Project     | `wasmchain`       |
| Owner       | `jamesstocktonj1` |
| Repository  | `wasmchain`       |
| Workflow    | `publish.yml`     |
| Environment | `pypi`            |
