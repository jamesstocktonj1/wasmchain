# Graph Report - agentpy  (2026-12-28)

## Corpus Check
- Corpus is ~4,513 words - fits in a single context window. You may not need a graph.

## Summary
- 221 nodes · 295 edges · 12 communities (9 shown, 3 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 1% AMBIGUOUS · INFERRED: 14 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- WASIp3 HTTP Transport
- Component Entry and Preload
- WASIp2 HTTP Transport
- SSL Shim Errors and Types
- Native Wheel Build
- SSL Context Stub
- Component Design and WIT Worlds
- WASIp3 Asyncio Gap Fillers
- HTTPX Patching
- Jiter Shim JSON Parser
- SSL MemoryBIO Stub
- Project Metadata

## God Nodes (most connected - your core abstractions)
1. `_SSLContext` - 19 edges
2. `_install_httpx()` - 13 edges
3. `send()` - 11 edges
4. `SSLError` - 9 edges
5. `_install_httpx()` - 9 edges
6. `send()` - 8 edges
7. `_install_requests()` - 7 edges
8. `MemoryBIO` - 6 edges
9. `WasiResponse` - 6 edges
10. `install()` - 6 edges

## Surprising Connections (you probably didn't know these)
- `IncomingHandler` --implements--> `wasi:http/incoming-handler export`  [INFERRED]
  src/agentpy/app.py → README.md
- `wasi:http/handler export` --semantically_similar_to--> `wasi:http/incoming-handler export`  [INFERRED] [semantically similar]
  wasi-0.3-port/README.md → README.md
- `Native wheel build for wasm32-wasip3 (unfinished)` --conceptually_related_to--> `Native wasm32-wasi dependency wheels`  [INFERRED]
  wasi-0.3-port/wheel-build/README.md → README.md
- `HttpHandler` --implements--> `wasi:http/handler export`  [INFERRED]
  wasi-0.3-port/src/agentpy/app.py → wasi-0.3-port/README.md
- `agentpy HTTP component (WASI 0.3 port)` --conceptually_related_to--> `agentpy HTTP component (WASI 0.2)`  [INFERRED]
  wasi-0.3-port/README.md → README.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Workarounds needed for Rust wasip3 wheel builds** — wasi_0_3_port_wheel_build_readme_maturin_target_rejection, wasi_0_3_port_wheel_build_readme_getrandom_wasip3_patch, wasi_0_3_port_wheel_build_repack, wasi_0_3_port_wheel_build_cargo_env, wasi_0_3_port_wheel_build_reactor [EXTRACTED 1.00]

## Communities (12 total, 3 thin omitted)

### Community 0 - "WASIp3 HTTP Transport"
Cohesion: 0.08
Nodes (14): install(), _install_httpx(), __aiter__(), handle_async_request(), translate(), _install_requests(), _method(), send() (+6 more)

### Community 1 - "Component Entry and Preload"
Cohesion: 0.09
Nodes (3): IncomingHandler, _message_text(), preload()

### Community 2 - "WASIp2 HTTP Transport"
Cohesion: 0.09
Nodes (7): install(), _install_requests(), send(), _method(), send(), WasiHttpError, WasiResponse

### Community 3 - "SSL Shim Errors and Types"
Cohesion: 0.10
Nodes (11): Certificate, _Paths, _slot(), SSLCertVerificationError, SSLEOFError, SSLError, SSLSession, SSLSyscallError (+3 more)

### Community 4 - "Native Wheel Build"
Cohesion: 0.10
Nodes (16): AR_wasm32_wasip3, CARGO_INCREMENTAL, CARGO_TARGET_WASM32_WASIP3_LINKER, CC_wasm32_wasip3, CFLAGS_wasm32_wasip3, PYO3_CONFIG_FILE, PYO3_CROSS, RUSTFLAGS (+8 more)

### Community 6 - "Component Design and WIT Worlds"
Cohesion: 0.14
Nodes (10): agentpy HTTP component (WASI 0.2), componentize-py, Native wasm32-wasi dependency wheels, wasi:http/incoming-handler export, wasi:http/proxy@0.2.6 world, agentpy HTTP component (WASI 0.3 port), wasi:http/handler export, wasi:http/service@0.3.0 world (+2 more)

### Community 7 - "WASIp3 Asyncio Gap Fillers"
Cohesion: 0.18
Nodes (3): install(), call_at(), call_later()

### Community 8 - "HTTPX Patching"
Cohesion: 0.26
Nodes (9): _install_httpx(), __aiter__(), build(), do_send(), handle_async_request(), handle_request(), __iter__(), translate() (+1 more)

### Community 9 - "Jiter Shim JSON Parser"
Cohesion: 0.27
Nodes (4): from_json(), _last_open_quote(), ParseError, _scan()

## Ambiguous Edges - Review These
- `reactor.c` → `Rust thread_local! destructor trap`  [AMBIGUOUS]
  wasi-0.3-port/wheel-build/README.md · relation: conceptually_related_to
- `Rust thread_local! destructor trap` → `__wasm_library_tls_info export requirement`  [AMBIGUOUS]
  wasi-0.3-port/wheel-build/README.md · relation: rationale_for

## Knowledge Gaps
- **13 isolated node(s):** `agentpy`, `PYO3_CONFIG_FILE`, `PYO3_CROSS`, `CARGO_INCREMENTAL`, `RUSTFLAGS` (+8 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 117 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **3 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Native wheel build for wasm32-wasip3 (unfinished)` connect `Native Wheel Build` to `Component Design and WIT Worlds`?**
  _High betweenness centrality (0.113) - this node is a cross-community bridge._
- **What connects `agentpy`, `PYO3_CONFIG_FILE`, `PYO3_CROSS` to the rest of the system?**
  _13 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `WASIp3 HTTP Transport` be split into smaller, more focused modules?**
  _Cohesion score 0.08108108108108109 - nodes in this community are weakly interconnected._
- **Why does `Native wasm32-wasi dependency wheels` connect `Component Design and WIT Worlds` to `Native Wheel Build`?**
  _High betweenness centrality (0.111) - this node is a cross-community bridge._
- **Should `Component Entry and Preload` be split into smaller, more focused modules?**
  _Cohesion score 0.09259259259259259 - nodes in this community are weakly interconnected._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `reactor.c` and `Rust thread_local! destructor trap`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._
- **What is the exact relationship between `Rust thread_local! destructor trap` and `__wasm_library_tls_info export requirement`?**
  _Edge tagged AMBIGUOUS (relation: rationale_for) - confidence is low._