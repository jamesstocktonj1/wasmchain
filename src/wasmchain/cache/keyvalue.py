"""A thin wrapper around the ``wasmcloud:keyvalue/store@0.2.0`` import."""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from componentize_py_types import Err
from wit.imports.wasmcloud.keyvalue_v0_2 import store as wit_store
from wit.imports.wasmcloud.keyvalue_v0_2 import types as t


class KeyValueError(Exception):
    """A failed key-value operation. ``error`` is the WIT error variant."""

    def __init__(self, error: Any):
        self.error = error
        super().__init__(f"keyvalue: {error!r}")


def digest(text: str) -> str:
    """A fixed-length key part. Some backends (NATS) restrict which characters a key may hold."""
    return hashlib.sha256(text.encode()).hexdigest()


@asynccontextmanager
async def open_bucket(identifier: str) -> AsyncIterator[t.Bucket]:
    """Open a bucket, raising :class:`KeyValueError` for any failure while it is used."""
    try:
        with await wit_store.open(identifier) as bucket:
            yield bucket
    except Err as e:
        raise KeyValueError(e.value) from None


async def put(bucket: t.Bucket, key: str, value: bytes, ttl: float | None) -> None:
    """Store ``value``, expiring after ``ttl`` seconds if given."""
    options = None
    if ttl is not None:
        options = t.SetOptions(ttl_ms=max(1, int(ttl * 1000)), if_not_exists=False)
    await bucket.set(key, value, options)


async def delete_prefix(bucket: t.Bucket, prefix: str) -> None:
    """Delete every key that starts with ``prefix``."""
    # Listed in full first: deleting while paging can make a backend skip keys.
    keys: list[str] = []
    cursor = None
    while True:
        page = await bucket.list_keys(prefix, cursor)
        keys += page.keys
        cursor = page.cursor
        if cursor is None:
            break
    for key in keys:
        await bucket.delete(key)
