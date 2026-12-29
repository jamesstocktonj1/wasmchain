# The wasm wheels that PyPI doesn't ship come from a GitHub release of this repo.
# To use locally built ones instead:
#   make build WHEEL_SOURCE="--find-links ../../dist"
WHEEL_SOURCE ?= --release wheels-v0.0.0

# Host variables passed to the guest; set them in the shell or in .env.
GUEST_ENV ?= OLLAMA_BASE_URL ANTHROPIC_API_KEY GOOGLE_API_KEY

.PHONY: build run bindings clean
build:
	uv run wasmchain build app --group examples $(WHEEL_SOURCE)

run: build
	set -a; if [ -f .env ]; then . ./.env; fi; set +a; \
	wasmtime serve -Scli -Sp3 -O pooling-allocator=n $(addprefix --env ,$(GUEST_ENV)) build/app.wasm

bindings:
	uv run wasmchain bindings

clean:
	rm -rf build bindings
