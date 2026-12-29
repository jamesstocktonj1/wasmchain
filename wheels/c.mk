# Compiles a C extension and packs it into a wheel. A package Makefile sets
# NAME and VERSION, includes this, and defines:
#   stage: fill $(STAGE) with the package and compile its module there
include $(dir $(lastword $(MAKEFILE_LIST)))common.mk

BUILD := $(WORK)/$(NAME)
STAGE := $(BUILD)/$(NAME)-$(VERSION)
INFO   = $(STAGE)/$(NAME)-$(VERSION).dist-info
WHEEL := $(DIST)/$(NAME)-$(VERSION)-$(WHEEL_TAG).whl

# Python and libc symbols are left to be resolved when the module is loaded.
LINK_SO := $(CC_WASM) -fPIC -O2 -isystem $(CPYTHON_INCLUDE) -shared -nostdlib \
  -Wl,--no-entry -Wl,--unresolved-symbols=import-dynamic -Wl,--allow-undefined \
  -L$(WASI_SYSROOT)/lib/wasm32-wasip3 -Wl,-l:libc.so
COMPILER_RT = $$($(CC_WASM) -print-libgcc-file-name)

all: $(WHEEL)

# $(call metadata,summary,license expression,license file names)
define metadata
	printf '%s\n' 'Metadata-Version: 2.4' 'Name: $(NAME)' 'Version: $(VERSION)' \
	  'Summary: $(1)' 'License-Expression: $(2)' $(foreach f,$(3),'License-File: $(f)') > $(INFO)/METADATA
	printf '%s\n' 'Wheel-Version: 1.0' 'Root-Is-Purelib: false' 'Tag: $(WHEEL_TAG)' > $(INFO)/WHEEL
endef

$(WHEEL): Makefile | $(PYCONFIG) $(VENV_PYTHON)
	rm -rf $(BUILD)
	mkdir -p $(INFO)/licenses $(DIST)
	$(MAKE) stage
	$(VENV_PYTHON) -m wheel pack -d $(DIST) $(STAGE)
