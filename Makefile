# Cross-builds the wasm32-wasip3 wheels into dist/. Linux only.
#
#   make                   every wheel
#   make PACKAGES=xxhash   only some
#   make clean             remove dist/ and the build cache
#
# Each wheels/<package>/Makefile says what to build; wheels/common.mk holds the
# Python version.
include wheels/common.mk

PACKAGES ?= pydantic-core cryptography pyyaml uuid-utils xxhash ormsgpack meteorjson

.DEFAULT_GOAL := wheels
.PHONY: wheels clean $(PACKAGES)

wheels: $(PACKAGES)
	$(VENV_PYTHON) scripts/check-wheel-abi.py \
	  --stable-abi $(CPYTHON_SRC)/Misc/stable_abi.toml $(DIST)/*wasi_wasm32.whl

$(PACKAGES):
	$(MAKE) -C wheels/$@

clean:
	rm -rf $(DIST) $(WORK)
