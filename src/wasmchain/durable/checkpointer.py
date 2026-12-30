"""A LangGraph checkpointer over NATS KV.

Each checkpoint and each pending write is its own key, so every write is atomic
and repeating a step is safe::

    <prefix>.cp.<thread>.<namespace>.<checkpoint id>
    <prefix>.wr.<thread>.<namespace>.<checkpoint id>.<task>.<index>

A value is a line of JSON followed by the serialized object. Only the async
methods are implemented.
"""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator, Iterable, Sequence
from contextlib import asynccontextmanager
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    WRITES_IDX_MAP,
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    get_checkpoint_id,
    get_checkpoint_metadata,
)
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

from wasmchain.durable.lease import NatsLease
from wasmchain.nats import Bucket, digest, open_bucket

# A checkpoint ID goes into keys and filters as it is, so no wildcards or dots.
_ID = re.compile(r"[A-Za-z0-9_=-]+")


def _config(thread_id: str, checkpoint_ns: str, checkpoint_id: str) -> RunnableConfig:
    return {"configurable": {"thread_id": thread_id, "checkpoint_ns": checkpoint_ns,
                             "checkpoint_id": checkpoint_id}}


def _id(checkpoint_id: str) -> str:
    if not _ID.fullmatch(checkpoint_id):
        raise ValueError(f"invalid checkpoint ID: {checkpoint_id!r}")
    return checkpoint_id


def _pack(header: dict[str, Any], blob: bytes) -> bytes:
    return json.dumps(header).encode() + b"\n" + blob


def _unpack(value: bytes) -> tuple[dict[str, Any], bytes]:
    header, _, blob = value.partition(b"\n")
    return json.loads(header), blob


class WasmNatsSaver(BaseCheckpointSaver):
    """Checkpoints in NATS KV, through ``wasmcloud:nats/kv``.

    A checkpoint holds the full state and must fit in one NATS message (1 MiB by
    default). Only LangGraph's and LangChain's own types are deserialized; list
    any other types kept in the graph state in ``allowed_types``.

    Args:
        bucket: A bucket the workload is granted; created if missing.
        ttl: Seconds until a checkpoint expires; ``None`` keeps it until deleted.
            A thread idle for longer is forgotten.
        prefix: Starts every key, to share a bucket with other data.
        allowed_types: Extra types that may be deserialized.
    """

    def __init__(self, *, bucket: str = "wasmchain", ttl: float | None = None,
                 prefix: str = "wasmchain",
                 allowed_types: Iterable[type | tuple[str, ...]] = ()):
        super().__init__(serde=JsonPlusSerializer(allowed_msgpack_modules=list(allowed_types)))
        self.bucket = bucket
        self.ttl = ttl
        self.prefix = f"{prefix}."

    @asynccontextmanager
    async def thread_lease(self, thread_id: str, ttl: int = 60) -> AsyncIterator[NatsLease]:
        """Hold ``thread_id`` for the block; see :class:`~wasmchain.durable.NatsLease`.

        A run that crashes leaves the lease behind, so the thread stays busy for
        up to ``ttl`` seconds. Call ``lease.acquire()`` again to extend it:
        ``ttl`` must be longer than the longest stretch between those calls.
        """
        lease = NatsLease(self.bucket, f"{self.prefix}lease.{digest(thread_id)}", thread_id, ttl)
        await lease.acquire()
        try:
            yield lease
        finally:
            await lease.release()

    def _checkpoint_key(self, thread_id: str, checkpoint_ns: str, checkpoint_id: str) -> str:
        return (f"{self.prefix}cp.{digest(thread_id)}.{digest(checkpoint_ns)}."
                f"{_id(checkpoint_id)}")

    def _writes_prefix(self, thread_id: str, checkpoint_ns: str, checkpoint_id: str) -> str:
        return (f"{self.prefix}wr.{digest(thread_id)}.{digest(checkpoint_ns)}."
                f"{_id(checkpoint_id)}.")

    async def aget_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        configurable = config["configurable"]
        thread_id = configurable["thread_id"]
        checkpoint_ns = configurable.get("checkpoint_ns", "")
        async with open_bucket(self.bucket) as bucket:
            if checkpoint_id := get_checkpoint_id(config):
                keys = [self._checkpoint_key(thread_id, checkpoint_ns, checkpoint_id)]
            else:
                # Checkpoint IDs sort by creation time.
                keys = sorted(await bucket.keys(
                    f"{self.prefix}cp.{digest(thread_id)}.{digest(checkpoint_ns)}.*"),
                    reverse=True)
            for key in keys:
                if value := await bucket.get(key):
                    return await self._tuple(bucket, value)
        return None

    async def alist(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> AsyncIterator[CheckpointTuple]:
        thread = checkpoint_ns = checkpoint_id = "*"
        if config:
            configurable = config["configurable"]
            thread = digest(configurable["thread_id"])
            if (ns := configurable.get("checkpoint_ns")) is not None:
                checkpoint_ns = digest(ns)
            if requested := get_checkpoint_id(config):
                checkpoint_id = _id(requested)
        before_id = get_checkpoint_id(before) if before else None

        # Read in full first, so the bucket is not held open while the caller iterates.
        tuples: list[CheckpointTuple] = []
        async with open_bucket(self.bucket) as bucket:
            keys = await bucket.keys(
                f"{self.prefix}cp.{thread}.{checkpoint_ns}.{checkpoint_id}")
            for key in sorted(keys, key=lambda k: k.rsplit(".", 1)[1], reverse=True):
                if limit is not None and len(tuples) >= limit:
                    break
                if before_id and key.rsplit(".", 1)[1] >= before_id:
                    continue
                if not (value := await bucket.get(key)):
                    continue
                metadata = _unpack(value)[0]["metadata"]
                if filter and any(metadata.get(k) != v for k, v in filter.items()):
                    continue
                tuples.append(await self._tuple(bucket, value))
        for item in tuples:
            yield item

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        configurable = config["configurable"]
        thread_id = configurable["thread_id"]
        checkpoint_ns = configurable.get("checkpoint_ns", "")
        type_, blob = self.serde.dumps_typed(checkpoint)
        value = _pack({
            "thread_id": thread_id, "checkpoint_ns": checkpoint_ns,
            "checkpoint_id": checkpoint["id"], "parent_id": get_checkpoint_id(config),
            "metadata": get_checkpoint_metadata(config, metadata), "type": type_,
        }, blob)
        async with open_bucket(self.bucket) as bucket:
            await bucket.set(self._checkpoint_key(thread_id, checkpoint_ns, checkpoint["id"]),
                             value, self.ttl)
        return _config(thread_id, checkpoint_ns, checkpoint["id"])

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        configurable = config["configurable"]
        prefix = self._writes_prefix(configurable["thread_id"],
                                     configurable.get("checkpoint_ns", ""),
                                     configurable["checkpoint_id"])
        async with open_bucket(self.bucket) as bucket:
            for position, (channel, item) in enumerate(writes):
                idx = WRITES_IDX_MAP.get(channel, position)
                type_, blob = self.serde.dumps_typed(item)
                key = f"{prefix}{digest(task_id)}.{idx}"
                value = _pack({"task_id": task_id, "task_path": task_path, "idx": idx,
                               "channel": channel, "type": type_}, blob)
                # Special writes (errors, interrupts, ...) have a negative index and
                # replace what is there; an ordinary write already saved is kept.
                if idx < 0:
                    await bucket.set(key, value, self.ttl)
                else:
                    await bucket.create(key, value, self.ttl)

    async def adelete_thread(self, thread_id: str) -> None:
        async with open_bucket(self.bucket) as bucket:
            for kind in ("cp", "wr"):
                await bucket.delete_prefix(f"{self.prefix}{kind}.{digest(thread_id)}.")

    async def _tuple(self, bucket: Bucket, value: bytes) -> CheckpointTuple:
        header, blob = _unpack(value)
        key = (header["thread_id"], header["checkpoint_ns"], header["checkpoint_id"])
        writes = []
        for write_key in await bucket.keys(self._writes_prefix(*key) + ">"):
            if stored := await bucket.get(write_key):
                writes.append(_unpack(stored))
        writes.sort(key=lambda w: (w[0]["task_path"], w[0]["task_id"], w[0]["idx"]))
        parent_id = header["parent_id"]
        return CheckpointTuple(
            config=_config(*key),
            checkpoint=self.serde.loads_typed((header["type"], blob)),
            metadata=header["metadata"],
            parent_config=_config(key[0], key[1], parent_id) if parent_id else None,
            pending_writes=[
                (w["task_id"], w["channel"], self.serde.loads_typed((w["type"], data)))
                for w, data in writes
            ],
        )
