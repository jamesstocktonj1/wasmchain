"""Set up a WebAssembly guest for LangChain and LangGraph.

Import this before anything else in the component's entry module. It patches
asyncio and the HTTP clients, then preloads the shared framework packages. For a
provider SDK that imports lazily, also call ``wasmchain.preload("<package>")``.
"""

from wasmchain.preload import preload
from wasmchain.shims import wasi_asyncio, wasi_http

__all__ = ["preload"]

# The patches go first, so that nothing preloaded binds the unpatched clients.
wasi_asyncio.install()
wasi_http.install()

# Providers are left out: preloading all of them makes the component too big to build.
preload("opentelemetry", "httpx", "httpx2", "httpcore", "httpcore2", "langchain_core",
        "langchain", "langgraph", "langsmith")
