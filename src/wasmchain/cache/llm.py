"""A LangChain cache for model responses."""

from __future__ import annotations

import json
from typing import Any

from langchain_core.caches import RETURN_VAL_TYPE, BaseCache
from langchain_core.load import dumps, loads
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.outputs import (
    ChatGeneration,
    ChatGenerationChunk,
    Generation,
    GenerationChunk,
)

from wasmchain.cache.keyvalue import delete_prefix, digest, open_bucket, put

# What a model returns. Anything else in the bucket is refused, so that whoever
# can write to it cannot make the guest construct arbitrary objects.
_ALLOWED = [AIMessage, AIMessageChunk, ChatGeneration, ChatGenerationChunk, Generation,
            GenerationChunk]
_SYNC = "only the async methods work: use ainvoke, not invoke"


class WasmKeyValueCache(BaseCache):
    """Model responses, cached through ``wasmcloud:keyvalue``.

    Pass it to a model (``ChatOllama(cache=...)``) or to
    ``langchain_core.globals.set_llm_cache``. A response is reused when both the
    messages and the model's settings are identical. Streaming calls
    (``astream``) are not cached.

    Args:
        bucket: A bucket the host provides.
        ttl: Seconds until an entry expires; ``None`` keeps it until cleared.
        prefix: Starts every key, to share a bucket with other data.
    """

    def __init__(self, *, bucket: str = "default", ttl: float | None = None,
                 prefix: str = "wasmchain"):
        self.bucket = bucket
        self.ttl = ttl
        self.prefix = f"{prefix}.llm."

    def _key(self, prompt: str, llm_string: str) -> str:
        return self.prefix + digest(json.dumps([prompt, llm_string]))

    async def alookup(self, prompt: str, llm_string: str) -> RETURN_VAL_TYPE | None:
        async with open_bucket(self.bucket) as bucket:
            value = await bucket.get(self._key(prompt, llm_string))
        if value is None:
            return None
        try:
            return loads(value.decode(), allowed_objects=_ALLOWED)
        except Exception:  # noqa: BLE001 - an unreadable entry is a miss, and is overwritten
            return None

    async def aupdate(self, prompt: str, llm_string: str, return_val: RETURN_VAL_TYPE) -> None:
        value = dumps(list(return_val)).encode()
        async with open_bucket(self.bucket) as bucket:
            await put(bucket, self._key(prompt, llm_string), value, self.ttl)

    async def aclear(self, **kwargs: Any) -> None:
        """Delete every cached response under this prefix."""
        async with open_bucket(self.bucket) as bucket:
            await delete_prefix(bucket, self.prefix)

    def lookup(self, prompt: str, llm_string: str) -> RETURN_VAL_TYPE | None:
        raise NotImplementedError(_SYNC)

    def update(self, prompt: str, llm_string: str, return_val: RETURN_VAL_TYPE) -> None:
        raise NotImplementedError(_SYNC)

    def clear(self, **kwargs: Any) -> None:
        raise NotImplementedError(_SYNC)
