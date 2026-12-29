"""Allow one run per thread at a time, using a row that expires."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from wasmchain.durable.postgres import Int4, query


class ThreadBusyError(Exception):
    """Another run holds the thread's lease."""


class Lease:
    def __init__(self, thread_id: str, ttl: int):
        self.thread_id = thread_id
        self.ttl = ttl
        self.owner = str(uuid.uuid4())

    async def acquire(self) -> None:
        """Claim the thread, or extend a claim already held."""
        rows = await query(
            """
            INSERT INTO leases (thread_id, owner, expires_at)
            VALUES ($1, $2, now() + make_interval(secs => $3::integer))
            ON CONFLICT (thread_id) DO UPDATE
            SET owner = excluded.owner, expires_at = excluded.expires_at
            WHERE leases.owner = excluded.owner OR leases.expires_at < now()
            RETURNING owner
            """,
            self.thread_id, self.owner, Int4(self.ttl),
        )
        if not rows:
            raise ThreadBusyError(f"thread {self.thread_id!r} already has a run in progress")

    async def release(self) -> None:
        await query("DELETE FROM leases WHERE thread_id = $1 AND owner = $2",
                    self.thread_id, self.owner)


@asynccontextmanager
async def thread_lease(thread_id: str, ttl: int = 60) -> AsyncIterator[Lease]:
    """Hold ``thread_id`` for the block.

    A run that crashes leaves the lease behind, so the thread stays busy for up
    to ``ttl`` seconds. Call ``lease.acquire()`` again to extend it: ``ttl`` must
    be longer than the longest stretch between those calls.
    """
    lease = Lease(thread_id, ttl)
    await lease.acquire()
    try:
        yield lease
    finally:
        await lease.release()
