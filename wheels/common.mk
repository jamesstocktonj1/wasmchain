# Shared by every wheel Makefile: the Python and wasi-sdk to build against,
# the CPython headers, and a host venv holding the build tools.
# Downloads and build trees live in $(WORK); `make clean` after changing a
# version here.

ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
DIST := $(ROOT)/dist
WORK := $(HOME)/.cache/wasmchain-wheels

PYTHON          := 3.15
CPYTHON_VERSION := 3.15.3
CPYTHON_URL     := https://www.python.org/ftp/python/$(CPYTHON_VERSION)/Python-$(CPYTHON_VERSION).tgz
CPYTHON_SHA256  := c2ff884704a084b8c9ef7b63f4ab2f1c533901fad36be52cfac6835be8e6baf6

WASI_SDK_PATH ?= /opt/wasi-sdk
WASI_SYSROOT  := $(WASI_SDK_PATH)/share/wasi-sysroot
CC_WASM       := $(WASI_SDK_PATH)/bin/clang --target=wasm32-wasip3 --sysroot=$(WASI_SYSROOT)

PY_TAG     := cp$(subst .,,$(PYTHON))
WHEEL_TAG  := $(PY_TAG)-$(PY_TAG)-wasi_wasm32
EXT_SUFFIX := .cpython-$(subst .,,$(PYTHON))-wasm32-wasi.so

CPYTHON_SRC     := $(WORK)/cpython
CPYTHON_PREFIX  := $(CPYTHON_SRC)/cross/install
CPYTHON_INCLUDE := $(CPYTHON_PREFIX)/include/python$(PYTHON)
PYCONFIG        := $(CPYTHON_INCLUDE)/pyconfig.h

VENV        := $(WORK)/venv
VENV_PYTHON := $(VENV)/bin/python

# $(call fetch,url,sha256,dir): download once, verify, unpack afresh into dir.
define fetch
	mkdir -p $(WORK)/downloads
	test -f $(WORK)/downloads/$(notdir $(1)) || curl -fsSL -o $(WORK)/downloads/$(notdir $(1)) $(1)
	echo "$(2)  $(WORK)/downloads/$(notdir $(1))" | sha256sum -c -
	rm -rf $(3)
	mkdir -p $(3)
	tar -xzf $(WORK)/downloads/$(notdir $(1)) -C $(3) --strip-components=1
endef

$(VENV_PYTHON):
	uv venv --python $(PYTHON) $(VENV)
	uv pip install --python $(VENV_PYTHON) wheel setuptools cffi cython==3.3.2 cmake==3.30.5

# The wheels only need CPython's headers, so configure the cross build and
# install those; CPython itself is never compiled. configure insists on a
# HOSTRUNNER, but nothing runs it.
$(PYCONFIG): | $(VENV_PYTHON)
	$(call fetch,$(CPYTHON_URL),$(CPYTHON_SHA256),$(CPYTHON_SRC))
	mkdir -p $(CPYTHON_SRC)/cross $(CPYTHON_PREFIX)/lib/python$(PYTHON)
	cd $(CPYTHON_SRC)/cross && \
	  CONFIG_SITE=../Platforms/WASI/config.site-wasm32-wasi \
	  HOSTRUNNER=wasmtime \
	  WASI_SDK_PATH=$(WASI_SDK_PATH) \
	  CFLAGS='--target=wasm32-wasip3 -fPIC' \
	  LDFLAGS='--target=wasm32-wasip3' \
	  ../Tools/wasm/wasi-env ../configure \
	    --host=wasm32-unknown-wasip3 --build=$$(../config.guess) \
	    --with-build-python=$(VENV_PYTHON) --prefix=$(CPYTHON_PREFIX) \
	    --enable-wasm-dynamic-linking --enable-ipv6 --disable-test-modules
	$(MAKE) -C $(CPYTHON_SRC)/cross inclinstall

.DEFAULT_GOAL := all
