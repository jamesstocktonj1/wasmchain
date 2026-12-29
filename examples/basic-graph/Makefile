# Where the wasm wheels that PyPI doesn't ship come from. Once a release is published, use:
#   --extra-index-url https://jamesstocktonj1.github.io/langchain-python-wheels/simple/
WHEEL_SOURCE ?= --find-links ../../../lanchain-python-wheels/dist

.PHONY: build run bindings clean
build:
	uv run wasmchain build app --group examples $(WHEEL_SOURCE)

run: build
	uv run wasmchain run build/app.wasm --env-file .env

bindings:
	uv run wasmchain bindings

clean:
	rm -rf build bindings
