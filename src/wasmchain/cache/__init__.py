"""LangChain and LangGraph caches over ``wasmcloud:keyvalue@0.2.0``.

:class:`WasmKeyValueCache` caches model responses (LangChain) and
:class:`WasmKeyValueNodeCache` caches node results (LangGraph). Only the async
methods (``ainvoke``, ...) work, and the component needs a wasmCloud host.

Import this after ``wasmchain``.
"""

from wasmchain.cache.keyvalue import KeyValueError
from wasmchain.cache.llm import WasmKeyValueCache
from wasmchain.cache.node import WasmKeyValueNodeCache

__all__ = ["KeyValueError", "WasmKeyValueCache", "WasmKeyValueNodeCache"]
