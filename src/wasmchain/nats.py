"""A thin wrapper around the ``wasmcloud:nats/kv@0.1.4`` import.

Expiry uses NATS per-key TTLs, which need a NATS server 2.11 or newer and a
bucket that allows them. A missing bucket is created that way through
``kv-admin``; the host must grant it with ``bucket-create-allow``.

A TTL can only be set when a key is created, so replacing a value that expires
purges the key first. TTLs are whole seconds, at least one.
"""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from componentize_py_types import Err
from wit.imports.wasmcloud.nats_v0_1 import kv as wit_kv
from wit.imports.wasmcloud.nats_v0_1 import kv_admin as wit_admin
from wit.imports.wasmcloud.nats_v0_1 import types as t

_BATCH = 64


class NatsError(Exception):
    """A failed NATS operation. ``error`` is the WIT error variant."""

    def __init__(self, error: Any):
        self.error = error
        super().__init__(f"nats: {error!r}")


def digest(text: str) -> str:
    """A fixed-length key part, since keys may only hold a few characters."""
    return hashlib.sha256(text.encode()).hexdigest()


def _conflict(error: Any) -> bool:
    """Whether a write was refused because the key was not in the expected state."""
    if isinstance(error, t.NatsError_RevisionMismatch):
        return True
    return isinstance(error, t.NatsError_Jetstream) and any(
        reason in error.value.lower() for reason in ("wrong last sequence", "already exists"))


class Bucket:
    """An open bucket. Values must not be empty: an expired key can read as one."""

    def __init__(self, raw: wit_kv.Bucket):
        self._raw = raw

    async def entry(self, key: str) -> tuple[bytes, int] | None:
        """The value and its revision, or None if the key is absent."""
        try:
            entry = await self._raw.get(key)
        except Err as e:
            if isinstance(e.value, t.NatsError_KeyNotFound):
                return None
            raise
        return (entry.value, entry.revision) if entry.value else None

    async def get(self, key: str) -> bytes | None:
        entry = await self.entry(key)
        return None if entry is None else entry[0]

    async def create(self, key: str, value: bytes, ttl: float | None = None) -> int | None:
        """Store ``value`` if the key is absent, and return its revision, else None."""
        try:
            if ttl is None:
                return await self._raw.create(key, value)
            return await self._raw.create_with_ttl(key, value, max(1000, int(ttl * 1000)))
        except Err as e:
            if _conflict(e.value):
                return None
            raise

    async def update(self, key: str, value: bytes, revision: int) -> int | None:
        """Replace the value at ``revision``, or return None if it has changed."""
        try:
            return await self._raw.update(key, value, revision)
        except Err as e:
            if _conflict(e.value):
                return None
            raise

    async def set(self, key: str, value: bytes, ttl: float | None = None) -> None:
        """Store ``value``, expiring after ``ttl`` seconds if given."""
        if ttl is None:
            await self._raw.put(key, value)
        elif await self.create(key, value, ttl) is None:
            await self._raw.purge(key)
            # If this loses to another writer, theirs is as recent as ours.
            await self.create(key, value, ttl)

    async def delete(self, key: str, revision: int) -> None:
        """Delete the key, unless it has changed since ``revision``."""
        try:
            await self._raw.delete_by_revision(key, revision)
        except Err as e:
            if not _conflict(e.value):
                raise

    async def keys(self, filter: str) -> list[str]:
        """Every key matching ``filter``. A key that just expired may be included."""
        # Not `keys()`, which stops at 1000.
        stream, done = await self._raw.select(filter, wit_kv.SelectOptions(
            include_tombstones=False, include_values=False, max_entries=0, timeout_ms=0))
        keys = []
        with stream, done:
            while not stream.writer_dropped:
                keys += [entry.key for entry in await stream.read(_BATCH)]
            result = await done.read()
        if isinstance(result, Err):
            raise NatsError(result.value)
        return keys

    async def delete_prefix(self, prefix: str) -> None:
        """Delete every key under ``prefix``, which must end with ``.``."""
        for key in await self.keys(prefix + ">"):
            await self._raw.purge(key)


async def _open(name: str) -> wit_kv.Bucket:
    try:
        return await wit_kv.open(name)
    except Err as e:
        if not isinstance(e.value, t.NatsError_NotFound):
            raise
    return await wit_admin.create_bucket(wit_admin.BucketConfig(
        bucket=name, history=1, max_age_ms=0, max_bytes=0, max_value_size=0,
        storage=wit_admin.StorageType.FILE, limit_marker_ttl_ms=1000))


@asynccontextmanager
async def open_bucket(name: str) -> AsyncIterator[Bucket]:
    """Open a bucket, raising :class:`NatsError` for any failure while it is used."""
    try:
        with await _open(name) as raw:
            yield Bucket(raw)
    except Err as e:
        raise NatsError(e.value) from None
