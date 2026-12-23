# usage: run from a crate dir; $1 = extra C include
export PYO3_CONFIG_FILE=${PYO3_CFG} PYO3_CROSS=1 CARGO_INCREMENTAL=0
export RUSTFLAGS="-C relocation-model=pic -C link-self-contained=no -C link-arg=-shared -C link-arg=-Wl,--export-if-defined=__wasm_library_tls_info -C link-arg=-nostartfiles -C link-arg=${REACTOR_O} -C link-arg=-Wl,--unresolved-symbols=import-dynamic -C link-arg=-Wl,--allow-undefined -C link-arg=-L/opt/wasi-sdk/share/wasi-sysroot/lib/wasm32-wasip3 -C link-arg=-Wl,-l:libc.so"
export CARGO_TARGET_WASM32_WASIP3_LINKER=/opt/wasi-sdk/bin/clang CC_wasm32_wasip3=/opt/wasi-sdk/bin/clang AR_wasm32_wasip3=/opt/wasi-sdk/bin/ar
export CFLAGS_wasm32_wasip3="--target=wasm32-wasip3 --sysroot=/opt/wasi-sdk/share/wasi-sysroot -isystem $HOME/cargo-target/cpython-3.15.3-sdk35/cpython/builddir/wasi/install/include/python3.15 -fPIC"
