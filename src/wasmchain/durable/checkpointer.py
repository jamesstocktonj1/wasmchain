"""A LangGraph checkpointer that stores its state in Postgres (see ``schema.sql``).

``PostgresSaver`` needs sockets, which the guest lacks. This one goes through the
host instead. Every write is a single statement, so it is atomic without a
transaction, and every write is an upsert, so repeating a step is safe.

Only the async methods are implemented.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Iterable, Sequence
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

from wasmchain.durable.postgres import Int4, Jsonb, query

_SELECT = """
SELECT thread_id, checkpoint_ns, checkpoint_id, parent_checkpoint_id, type, checkpoint, metadata
FROM checkpoints
"""


def _config(thread_id: str, checkpoint_ns: str, checkpoint_id: str) -> RunnableConfig:
    return {"configurable": {"thread_id": thread_id, "checkpoint_ns": checkpoint_ns,
                             "checkpoint_id": checkpoint_id}}


class WasmPostgresSaver(BaseCheckpointSaver):
    """Checkpoints in Postgres, through ``wasmcloud:postgres``.

    Only LangGraph's and LangChain's own types are deserialized, so that whoever
    can write to the database cannot run code in the guest. List any other types
    kept in the graph state in ``allowed_types``.
    """

    def __init__(self, *, allowed_types: Iterable[type | tuple[str, ...]] = ()):
        super().__init__(serde=JsonPlusSerializer(allowed_msgpack_modules=list(allowed_types)))

    async def aget_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        configurable = config["configurable"]
        sql = _SELECT + "WHERE thread_id = $1 AND checkpoint_ns = $2"
        params = [configurable["thread_id"], configurable.get("checkpoint_ns", "")]
        if checkpoint_id := get_checkpoint_id(config):
            sql += " AND checkpoint_id = $3"
            params.append(checkpoint_id)
        else:
            # Checkpoint IDs sort by creation time.
            sql += " ORDER BY checkpoint_id DESC LIMIT 1"
        rows = await query(sql, *params)
        return await self._tuple(rows[0]) if rows else None

    async def alist(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> AsyncIterator[CheckpointTuple]:
        clauses: list[str] = []
        params: list[Any] = []

        def where(clause: str, value: Any) -> None:
            params.append(value)
            clauses.append(clause.format(f"${len(params)}"))

        if config:
            configurable = config["configurable"]
            where("thread_id = {}", configurable["thread_id"])
            if (checkpoint_ns := configurable.get("checkpoint_ns")) is not None:
                where("checkpoint_ns = {}", checkpoint_ns)
            if checkpoint_id := get_checkpoint_id(config):
                where("checkpoint_id = {}", checkpoint_id)
        if filter:
            where("metadata @> {}", Jsonb(json.dumps(filter)))
        if before and (before_id := get_checkpoint_id(before)):
            where("checkpoint_id < {}", before_id)

        sql = _SELECT
        if clauses:
            sql += "WHERE " + " AND ".join(clauses)
        sql += " ORDER BY checkpoint_id DESC"
        if limit is not None:
            params.append(limit)
            sql += f" LIMIT ${len(params)}"

        for row in await query(sql, *params):
            yield await self._tuple(row)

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
        await query(
            """
            INSERT INTO checkpoints (thread_id, checkpoint_ns, checkpoint_id,
                                     parent_checkpoint_id, type, checkpoint, metadata)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            ON CONFLICT (thread_id, checkpoint_ns, checkpoint_id) DO UPDATE
            SET type = excluded.type, checkpoint = excluded.checkpoint,
                metadata = excluded.metadata
            """,
            thread_id, checkpoint_ns, checkpoint["id"], get_checkpoint_id(config), type_, blob,
            Jsonb(json.dumps(get_checkpoint_metadata(config, metadata))),
        )
        return _config(thread_id, checkpoint_ns, checkpoint["id"])

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        configurable = config["configurable"]
        key = (configurable["thread_id"], configurable.get("checkpoint_ns", ""),
               configurable["checkpoint_id"], task_id)

        # One statement cannot update a row twice, so the last write to an index wins.
        rows: dict[int, tuple[Any, ...]] = {}
        for position, (channel, value) in enumerate(writes):
            idx = WRITES_IDX_MAP.get(channel, position)
            type_, blob = self.serde.dumps_typed(value)
            rows[idx] = (*key, Int4(idx), task_path, channel, type_, blob)
        if not rows:
            return

        width = len(next(iter(rows.values())))
        values = ", ".join(
            "(" + ", ".join(f"${row * width + column + 1}" for column in range(width)) + ")"
            for row in range(len(rows)))
        # Special writes (errors, interrupts, ...) have a negative index and replace
        # what is there; an ordinary write that was already saved is kept.
        await query(
            f"""
            INSERT INTO checkpoint_writes (thread_id, checkpoint_ns, checkpoint_id, task_id,
                                           idx, task_path, channel, type, value)
            VALUES {values}
            ON CONFLICT (thread_id, checkpoint_ns, checkpoint_id, task_id, idx) DO UPDATE
            SET channel = excluded.channel, type = excluded.type, value = excluded.value,
                task_path = excluded.task_path
            WHERE excluded.idx < 0
            """,
            *(param for row in rows.values() for param in row),
        )

    async def adelete_thread(self, thread_id: str) -> None:
        await query(
            """
            WITH writes AS (DELETE FROM checkpoint_writes WHERE thread_id = $1)
            DELETE FROM checkpoints WHERE thread_id = $1
            """,
            thread_id,
        )

    async def _tuple(self, row: dict[str, Any]) -> CheckpointTuple:
        key = (row["thread_id"], row["checkpoint_ns"], row["checkpoint_id"])
        writes = await query(
            """
            SELECT task_id, channel, type, value FROM checkpoint_writes
            WHERE thread_id = $1 AND checkpoint_ns = $2 AND checkpoint_id = $3
            ORDER BY task_path, task_id, idx
            """,
            *key,
        )
        parent_id = row["parent_checkpoint_id"]
        return CheckpointTuple(
            config=_config(*key),
            checkpoint=self.serde.loads_typed((row["type"], row["checkpoint"])),
            metadata=json.loads(row["metadata"]),
            parent_config=_config(key[0], key[1], parent_id) if parent_id else None,
            pending_writes=[
                (w["task_id"], w["channel"], self.serde.loads_typed((w["type"], w["value"])))
                for w in writes
            ],
        )
