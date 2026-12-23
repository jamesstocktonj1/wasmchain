# Building the native wheels for wasm32-wasip3 (unfinished)

Status (componentize-py 0.26.0, wasi-sdk 35, Rust 1.100.1):

- C extensions work: `xxhash` built with `clang --target=wasm32-wasip3` loads and
  computes correct hashes. Same compile and link flags as the wasip2 Makefile.
- Rust extensions do not work yet: `pydantic-core` compiles and packages, but traps
  while the component initialises. A minimal Rust library reproduces it as soon as
  it uses `thread_local!` with a destructor.
- Likely cause: componentize-py's C library expects each library with thread-local
  storage to export `__wasm_library_tls_info`. wasi-sdk 35's `wasm-ld` does not
  contain that symbol name. componentize-py builds with a wasi-sdk 34 fork
  (dicej, `-shared-library-exceptions`). Untested whether it fixes this.

Needed for the Rust builds so far:

- maturin 1.16.0 rejects the target, so build with `cargo` and swap the module into
  the wasip2 wheel (`repack.sh`, tagged `wasip3_wasm32`).
- getrandom 0.3.x has no wasip3 backend (`getrandom-0.3.4-wasip3.patch`).
- `reactor.c` replaces crt1-reactor.o (`cargo-env.sh`, set `REACTOR_O` and `PYO3_CFG`).
  It may prove unnecessary once the thread-local problem is fixed.

`cargo-env.sh` and `repack.sh` were tidied after use and not rerun.

Separate bug, present in the current wasip2 wheel too: xxhash's no-argument
methods (e.g. `.intdigest()`) trap with `indirect call type mismatch`.
