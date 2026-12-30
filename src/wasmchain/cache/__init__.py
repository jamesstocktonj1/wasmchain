"""LangChain and LangGraph caches over NATS KV (``wasmcloud:nats/kv@0.1.4``).

:class:`WasmNatsCache` caches model responses (LangChain) and
:class:`WasmNatsNodeCache` caches node results (LangGraph). Only the async
methods (``ainvoke``, ...) work, and the component needs a wasmCloud host and a
NATS server 2.11 or newer.

Import this after ``wasmchain``.
"""

from wasmchain.cache.llm import WasmNatsCache
from wasmchain.cache.node import WasmNatsNodeCache
from wasmchain.nats import NatsError

__all__ = ["NatsError", "WasmNatsCache", "WasmNatsNodeCache"]
