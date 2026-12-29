# Builds a PyO3 package's wheel from its sdist. A package Makefile sets NAME,
# VERSION, URL and SHA256, then includes this.
include $(dir $(lastword $(MAKEFILE_LIST)))common.mk

TAG    ?= $(WHEEL_TAG)
EXT    ?= $(EXT_SUFFIX)
LOCKED ?= --locked
BUILD  := $(WORK)/$(NAME)
WHEEL  := $(DIST)/$(NAME)-$(VERSION)-$(TAG).whl

RUSTFLAGS_WASM := -C relocation-model=pic -C link-self-contained=no \
  -C link-arg=-Wl,--no-entry \
  -C link-arg=-Wl,--unresolved-symbols=import-dynamic \
  -C link-arg=-Wl,--allow-undefined \
  -C link-arg=-L$(WASI_SYSROOT)/lib/wasm32-wasip3 \
  -C link-arg=-Wl,-l:libc.so \
  -C link-arg=-Wl,--export-if-defined=__wasm_library_tls_info

all: $(WHEEL)

$(WHEEL): Makefile $(wildcard patches*/*.patch) $(ROOT)/scripts/build-rust-wheel.py $(DEPS) | $(PYCONFIG) $(VENV_PYTHON)
	$(call fetch,$(URL),$(SHA256),$(BUILD)/src)
	for p in $(abspath $(wildcard patches*/*.patch)); do patch -d $(BUILD)/src -p1 < $$p || exit 1; done
	printf '%s\n' implementation=CPython version=$(PYTHON) shared=true abi3=false \
	  build_flags= suppress_build_script_link_lines=true ext_suffix=$(EXT_SUFFIX) > $(BUILD)/pyo3.txt
	cd $(BUILD)/src && \
	  PYO3_CONFIG_FILE=$(BUILD)/pyo3.txt \
	  PYO3_CROSS=1 \
	  PYO3_PYTHON=$(VENV_PYTHON) \
	  PYO3_CROSS_LIB_DIR=$(CPYTHON_PREFIX)/lib/python$(PYTHON) \
	  WASI_SYSROOT=$(WASI_SYSROOT) \
	  RUSTFLAGS='$(RUSTFLAGS_WASM) $(RUSTFLAGS_EXTRA)' \
	  CC_wasm32_wasip3=$(WASI_SDK_PATH)/bin/clang \
	  AR_wasm32_wasip3=$(WASI_SDK_PATH)/bin/ar \
	  CFLAGS_wasm32_wasip3='--target=wasm32-wasip3 --sysroot=$(WASI_SYSROOT) -isystem $(CPYTHON_INCLUDE) -fPIC' \
	  CARGO_TARGET_WASM32_WASIP3_LINKER=$(WASI_SDK_PATH)/bin/clang \
	  $(BUILD_ENV) \
	  $(VENV_PYTHON) $(ROOT)/scripts/build-rust-wheel.py $(LOCKED) --target wasm32-wasip3 \
	    --tag $(TAG) --ext-suffix $(EXT) --out $(DIST) .
	$(POST_BUILD)
