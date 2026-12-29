NAME    := xxhash
VERSION := 4.1.0
URL     := https://files.pythonhosted.org/packages/c9/b5/3d11d3830ace56d67ea83136c24385c3b07da5a9bc62b73b0b94ac096da3/xxhash-$(VERSION).tar.gz
SHA256  := c9b288e4c1f5dae54417bc8a05e6f6daf505783d916b4783f4dd2f2e7d5db486

include ../c.mk

SRC := $(BUILD)/src

stage:
	$(call fetch,$(URL),$(SHA256),$(SRC))
	cp -r $(SRC)/xxhash $(STAGE)/
	$(LINK_SO) -I$(SRC)/deps/xxhash $(SRC)/src/_xxhash.c $(SRC)/deps/xxhash/xxhash.c \
	  $(COMPILER_RT) -o $(STAGE)/xxhash/_xxhash$(EXT_SUFFIX)
	cp $(SRC)/LICENSE $(INFO)/licenses/LICENSE
	cp $(SRC)/deps/xxhash/LICENSE $(INFO)/licenses/LICENSE.xxhash
	$(call metadata,xxhash for wasm32-wasip3,BSD-2-Clause,LICENSE LICENSE.xxhash)
