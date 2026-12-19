SHELL := bash
WASM := build/hello.wasm
# Directory holding wasm32-wasi (cp315) builds of native deps such as pydantic_core.
# These must come BEFORE the venv so they shadow the host x86_64 extensions.
WASM_SITE ?= build/wasm-site
VENV_SITE := .venv/lib/python3.14/site-packages

.PHONY: build bindings run clean
build: $(WASM)

# Native deps built from source in ../lanchain-python-wheels (cp315 = the CPython that
# componentize-py embeds). Unpacked into WASM_SITE, which must precede the venv on the path.
WHEELS_DIR ?= ../lanchain-python-wheels
WASM_WHEELS := pydantic-core/out/pydantic_core-*-cp315-*.whl \
               uuid-utils/out/uuid_utils-*-abi3-*.whl \
               xxhash/out/xxhash-*-cp315-*.whl \
               ormsgpack/out/ormsgpack-*-cp315-*.whl \
               meteorjson/out/meteorjson-*-cp315-*.whl

$(WASM_SITE)/.installed: $(wildcard $(addprefix $(WHEELS_DIR)/,$(WASM_WHEELS)))
	rm -rf $(WASM_SITE) && mkdir -p $(WASM_SITE)
	@for w in $(addprefix $(WHEELS_DIR)/,$(WASM_WHEELS)); do \
	  test -f $$w || { echo "missing wheel: $$w (build ../lanchain-python-wheels first)"; exit 1; }; \
	  echo "unpack $$w"; python3 -I -m zipfile -e $$w $(WASM_SITE); \
	done
	touch $@

$(WASM): $(WASM_SITE)/.installed $(wildcard src/agentpy/*.py) $(wildcard shims/*.py) pyproject.toml uv.lock $(wildcard wit/*.wit)
	@mkdir -p build
	uv run componentize-py -d wit -w hello componentize agentpy.app -p src -p shims -p $(WASM_SITE) -p $(VENV_SITE) -o $@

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
	exec wasmtime serve -Scli "$${args[@]}" $(WASM)

clean:
	rm -rf build bindings
