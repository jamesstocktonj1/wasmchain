# The wasm wheels that PyPI doesn't ship come from a GitHub release of this repo.
# To use locally built ones instead:
#   make build WHEEL_SOURCE="--find-links ../../dist"
WHEEL_SOURCE ?= --release wheels-v0.0.0

.PHONY: build run bindings clean
build:
	uv run wasmchain build app --group examples $(WHEEL_SOURCE)

# `wash dev` runs `make build` itself; see .wash/config.yaml.
run:
	wash dev

bindings:
	uv run wasmchain bindings

clean:
	rm -rf build bindings
