NAME    := pydantic_core
VERSION := 2.50.5
URL     := https://files.pythonhosted.org/packages/source/p/pydantic_core/pydantic_core-$(VERSION).tar.gz
SHA256  := 1e740886083ff95530d694e6a3f09ed914bcf92a496d16acd307c6c3484fc36d

# getrandom (via ahash) has no wasip3 backend; the patch adds a custom one,
# which changes the lockfile.
RUSTFLAGS_EXTRA := --cfg getrandom_backend="custom"
LOCKED          :=

include ../rust.mk
