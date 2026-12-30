"""A LangGraph cache for node results."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from langgraph.cache.base import BaseCache, FullKey, Namespace
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

from wasmchain.nats import digest, open_bucket

_SYNC = "only the async methods work: use ainvoke, not invoke"


class WasmNatsNodeCache(BaseCache[Any]):
    """Node results, cached through ``wasmcloud:nats/kv``.

    Compile a graph with it (``compile(cache=...)``) and give a node a
    ``CachePolicy`` to cache it. The policy's ``ttl`` sets when entries expire.

    Only LangGraph's and LangChain's own types are deserialized. List any other
    types that cached nodes return in ``allowed_types``.

    Args:
        bucket: A bucket the workload is granted; created if missing.
        prefix: Starts every key, to share a bucket with other data.
        allowed_types: Extra types that may be deserialized.
    """

    def __init__(self, *, bucket: str = "wasmchain", prefix: str = "wasmchain",
                 allowed_types: Iterable[type | tuple[str, ...]] = ()):
        super().__init__(serde=JsonPlusSerializer(
            pickle_fallback=False, allowed_msgpack_modules=list(allowed_types)))
        self.bucket = bucket
        self.prefix = f"{prefix}.node."

    def _namespace(self, namespace: Namespace) -> str:
        return f"{self.prefix}{digest(json.dumps(list(namespace)))}."

    def _key(self, key: FullKey) -> str:
        namespace, name = key
        return self._namespace(namespace) + digest(name)

    async def aget(self, keys: Sequence[FullKey]) -> dict[FullKey, Any]:
        values: dict[FullKey, Any] = {}
        if not keys:
            return values
        async with open_bucket(self.bucket) as bucket:
            for key in keys:
                entry = await bucket.get(self._key(key))
                if entry is not None:
                    # The serializer's type tag, then the payload.
                    type_, _, blob = entry.partition(b"\0")
                    values[key] = self.serde.loads_typed((type_.decode(), blob))
        return values

    async def aset(self, pairs: Mapping[FullKey, tuple[Any, int | None]]) -> None:
        if not pairs:
            return
        async with open_bucket(self.bucket) as bucket:
            for key, (value, ttl) in pairs.items():
                type_, blob = self.serde.dumps_typed(value)
                await bucket.set(self._key(key), type_.encode() + b"\0" + blob, ttl)

    async def aclear(self, namespaces: Sequence[Namespace] | None = None) -> None:
        prefixes = ([self.prefix] if namespaces is None
                    else [self._namespace(namespace) for namespace in namespaces])
        async with open_bucket(self.bucket) as bucket:
            for prefix in prefixes:
                await bucket.delete_prefix(prefix)

    def get(self, keys: Sequence[FullKey]) -> dict[FullKey, Any]:
        raise NotImplementedError(_SYNC)

    def set(self, pairs: Mapping[FullKey, tuple[Any, int | None]]) -> None:
        raise NotImplementedError(_SYNC)

    def clear(self, namespaces: Sequence[Namespace] | None = None) -> None:
        raise NotImplementedError(_SYNC)
