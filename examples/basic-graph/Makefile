# Where the wasm wheels that PyPI doesn't ship come from: by default the ones
# `make wheels` builds in the repo root.
WHEEL_SOURCE ?= --find-links ../../dist

# Host variables passed to the guest; set them in the shell or in .env.
GUEST_ENV ?= OLLAMA_BASE_URL ANTHROPIC_API_KEY GOOGLE_API_KEY

.PHONY: build run bindings clean
build:
	uv run wasmchain build app --group examples $(WHEEL_SOURCE)

run: build
	set -a; if [ -f .env ]; then . ./.env; fi; set +a; \
	wasmtime serve -Scli -Sp3 $(addprefix --env ,$(GUEST_ENV)) build/app.wasm

bindings:
	uv run wasmchain bindings

clean:
	rm -rf build bindings
