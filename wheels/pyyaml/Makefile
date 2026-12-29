NAME    := pyyaml
VERSION := 6.0.4
URL     := https://files.pythonhosted.org/packages/source/p/pyyaml/pyyaml-$(VERSION).tar.gz
SHA256  := e24bf71af8a432d7808fabff134d38dfe16d3cbb41f2873bb4b1e42422de0a1a

# Compiled into the extension.
LIBYAML_URL    := https://github.com/yaml/libyaml/releases/download/0.2.5/yaml-0.2.5.tar.gz
LIBYAML_SHA256 := c642ae9b75fee120b2d96c712538bd2cf283228d2337df2cf2988e3c02678ef4

include ../c.mk

SRC     := $(BUILD)/src
LIBYAML := $(BUILD)/libyaml

stage:
	$(call fetch,$(URL),$(SHA256),$(SRC))
	$(call fetch,$(LIBYAML_URL),$(LIBYAML_SHA256),$(LIBYAML))
	cp -r $(SRC)/lib/yaml $(SRC)/lib/_yaml $(STAGE)/
	$(VENV)/bin/cython -3 $(SRC)/yaml/_yaml.pyx -o $(BUILD)/_yaml.c
	$(LINK_SO) -I$(LIBYAML)/include -I$(SRC)/yaml \
	  -DYAML_VERSION_MAJOR=0 -DYAML_VERSION_MINOR=2 -DYAML_VERSION_PATCH=5 \
	  -DYAML_VERSION_STRING='"0.2.5"' \
	  $(BUILD)/_yaml.c $(LIBYAML)/src/*.c $(COMPILER_RT) -o $(STAGE)/yaml/_yaml$(EXT_SUFFIX)
	mkdir $(INFO)/licenses/libyaml
	cp $(SRC)/LICENSE $(INFO)/licenses/LICENSE
	cp $(LIBYAML)/License $(INFO)/licenses/libyaml/License
	$(call metadata,PyYAML for wasm32-wasip3,MIT,LICENSE libyaml/License)
