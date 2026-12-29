NAME    := cryptography
VERSION := 51.0.1
URL     := https://files.pythonhosted.org/packages/e5/a7/3c9b78fd33e9c264b88fb9233dba784eb3516c892386b404f93e4cb5c68b/cryptography-$(VERSION).tar.gz
SHA256  := 1f763c5bcb70bd3edcf94ba085ea576de3e1f8ca77703b7c06838a67762d7483

# AWS-LC stands in for OpenSSL. Keep it at the version cryptography's CI
# tests against.
AWS_LC_VERSION := 5.15.0
AWS_LC_URL     := https://github.com/aws/aws-lc/archive/refs/tags/v$(AWS_LC_VERSION).tar.gz
AWS_LC_SHA256  := 66e7132566cf2356b16ae79a9b57ea7a75ad6d65a41408753b08569c7db02921
BINDGEN_VERSION := 0.73.2

# Built with PyO3's abi3 feature.
TAG := cp315-abi3-wasi_wasm32
EXT := .abi3.so

AWS_LC      = $(WORK)/aws-lc
BINDGEN     = $(WORK)/bindgen/bin/bindgen
DEPS        = $(AWS_LC)/install/lib/libcrypto.a $(BINDGEN) add-licenses.py
# build.rs runs `python3`, which needs cffi and setuptools from the venv.
BUILD_ENV   = PATH=$(VENV)/bin:$(WORK)/bindgen/bin:$$PATH \
  OPENSSL_DIR=$(AWS_LC)/install OPENSSL_STATIC=1 AWS_LC_INSTALL_DIR=$(AWS_LC)/install \
  BINDGEN_EXTRA_CLANG_ARGS_wasm32_wasip3=--sysroot=$(WASI_SYSROOT)

# AWS-LC is linked into the module, so its licenses go in the wheel too.
define POST_BUILD
	rm -rf $(BUILD)/unpack
	$(VENV_PYTHON) -m wheel unpack -d $(BUILD)/unpack $(WHEEL)
	$(VENV_PYTHON) add-licenses.py $(BUILD)/unpack/*/*.dist-info aws-lc $(AWS_LC)/src/LICENSE $(AWS_LC)/src/NOTICE
	$(VENV_PYTHON) add-licenses.py $(BUILD)/unpack/*/*.dist-info aws-lc/fiat $(AWS_LC)/src/third_party/fiat/LICENSE
	$(VENV_PYTHON) -m wheel pack -d $(DIST) $(BUILD)/unpack/*
endef

include ../rust.mk

$(BINDGEN):
	cargo install --root $(WORK)/bindgen --locked bindgen-cli@$(BINDGEN_VERSION)

$(AWS_LC)/install/lib/libcrypto.a: | $(VENV_PYTHON)
	$(call fetch,$(AWS_LC_URL),$(AWS_LC_SHA256),$(AWS_LC)/src)
	$(VENV)/bin/cmake -S $(AWS_LC)/src -B $(AWS_LC)/build \
	  -DCMAKE_TOOLCHAIN_FILE=$(WASI_SDK_PATH)/share/cmake/wasi-sdk-p3.cmake \
	  -DCMAKE_INSTALL_PREFIX=$(AWS_LC)/install -DCMAKE_BUILD_TYPE=Release \
	  -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTING=OFF -DBUILD_TOOL=OFF \
	  -DDISABLE_PERL=ON -DDISABLE_GO=ON -DOPENSSL_NO_ASM=ON \
	  -DCMAKE_C_FLAGS='-fPIC -D_WASI_EMULATED_SIGNAL -D_WASI_EMULATED_GETPID -D_WASI_EMULATED_PROCESS_CLOCKS -Wno-error=unused-but-set-global'
	$(VENV)/bin/cmake --build $(AWS_LC)/build --parallel
	$(VENV)/bin/cmake --install $(AWS_LC)/build
