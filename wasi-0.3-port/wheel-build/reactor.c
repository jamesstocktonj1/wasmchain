/* Stand-in for crt1-reactor.o in a shared extension module: run constructors only.
 * The crt version also initialises the thread pointer, which the host libc owns. */
extern void __wasm_call_ctors(void);
__attribute__((export_name("_initialize"))) void _initialize(void) { __wasm_call_ctors(); }
