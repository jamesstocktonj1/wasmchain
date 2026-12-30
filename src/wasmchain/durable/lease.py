"""Allow one run per thread at a time, using a key that lapses."""

from __future__ import annotations

import json
import time
import uuid

from wasmchain.nats import open_bucket


class ThreadBusyError(Exception):
    """Another run holds the thread's lease."""


class NatsLease:
    """A claim on a thread: a key holding its owner and when it lapses."""

    def __init__(self, bucket: str, key: str, thread_id: str, ttl: int):
        self.bucket = bucket
        self.key = key
        self.thread_id = thread_id
        self.ttl = ttl
        self.owner = str(uuid.uuid4())
        self.revision: int | None = None

    async def acquire(self) -> None:
        """Claim the thread, or extend a claim already held."""
        # Not a NATS TTL: that cannot be extended without releasing the key.
        value = json.dumps({"owner": self.owner, "expires": time.time() + self.ttl}).encode()
        async with open_bucket(self.bucket) as bucket:
            revision = await bucket.create(self.key, value)
            if revision is None and (entry := await bucket.entry(self.key)):
                held = json.loads(entry[0])
                if held["owner"] == self.owner or held["expires"] < time.time():
                    revision = await bucket.update(self.key, value, entry[1])
        if revision is None:
            raise ThreadBusyError(f"thread {self.thread_id!r} already has a run in progress")
        self.revision = revision

    async def release(self) -> None:
        if self.revision is not None:
            async with open_bucket(self.bucket) as bucket:
                await bucket.delete(self.key, self.revision)
