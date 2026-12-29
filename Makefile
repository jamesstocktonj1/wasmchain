SHELL := bash
WASM := build/hello.wasm
# wasm32-wasip3 (cp315 = the CPython that componentize-py embeds) install of all guest deps.
WASM_SITE ?= build/wasm-site
# Where pip finds the native wheels that PyPI doesn't ship. Once a release is published, use:
#   --extra-index-url https://jamesstocktonj1.github.io/langchain-python-wheels/simple/
WHEELS_DIR ?= ../lanchain-python-wheels/dist
WHEEL_SOURCE ?= --find-links $(WHEELS_DIR)

.PHONY: build bindings run clean
build: $(WASM)

# Excluded: jiter (shimmed), zstandard (optional, no wasm wheel), cffi (wheel lacks RECORD,
# so pip rejects it). --no-deps stops pip pulling them back in; uv.lock lists every dependency.
$(WASM_SITE)/.installed: uv.lock Makefile $(wildcard $(WHEELS_DIR)/*.whl)
	rm -rf $(WASM_SITE) && mkdir -p build
	uv export --frozen --no-dev --no-emit-project --no-hashes \
	  --no-emit-package jiter --no-emit-package zstandard --no-emit-package cffi \
	  -o build/wasm-requirements.txt > /dev/null
	uvx pip install --no-deps --target $(WASM_SITE) --platform wasi_wasm32 \
	  --python-version 3.15 --implementation cp --abi cp315 --abi abi3 --abi none \
	  --only-binary=:all: $(WHEEL_SOURCE) -r build/wasm-requirements.txt
	touch $@

$(WASM): $(WASM_SITE)/.installed $(wildcard src/agentpy/*.py) $(wildcard shims/*.py) pyproject.toml uv.lock $(wildcard wit/*.wit)
	@mkdir -p build
	uv run componentize-py -d wit -w hello componentize agentpy.app -p src -p shims -p $(WASM_SITE) -o $@

# Generate typed bindings for editor completion (gitignored)
bindings:
	uv run componentize-py -d wit -w hello bindings bindings

run: build
	@# Only variables listed in .env (KEY=VALUE lines) are passed to the guest, not the whole host environment.
	@touch .env; set -a; . ./.env; set +a; args=(); \
	while IFS="=" read -r k _ || [[ -n $$k ]]; do \
	  [[ $$k =~ ^[A-Za-z_][A-Za-z0-9_]*$$ ]] && args+=(--env "$$k=$${!k}"); \
	done < .env; \
	echo "guest env: $$(( $${#args[@]} / 2 )) var(s) from .env"; \
	exec wasmtime serve -Scli -Sp3 "$${args[@]}" $(WASM)

clean:
	rm -rf build bindings
