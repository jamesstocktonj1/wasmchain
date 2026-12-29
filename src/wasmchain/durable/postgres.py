"""A thin wrapper around the ``wasmcloud:postgres/query@0.2.0`` import.

Parameters are converted by Python type, so the type Postgres infers for each
``$n`` must match: ``int`` is sent as ``int8`` (wrap it in :class:`Int4` for an
``integer``), ``str`` as ``text``, ``bytes`` as ``bytea`` and :class:`Jsonb` as
``jsonb``. Each call is its own statement; the interface has no transactions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from componentize_py_types import Err
from wit.imports.wasmcloud.postgres_v0_2 import query as wit_query
from wit.imports.wasmcloud.postgres_v0_2 import types as t

_ROW_BATCH = 64


@dataclass(frozen=True)
class Int4:
    value: int


@dataclass(frozen=True)
class Jsonb:
    """A JSON document, already serialized."""

    value: str


class PostgresError(Exception):
    """A failed query. ``code`` is the SQLSTATE if the database rejected it."""

    def __init__(self, error: Any):
        self.error = error
        self.code: str | None = None
        if isinstance(error, t.Error_QueryFailed):
            self.code = error.value.code
            message = f"{error.value.code}: {error.value.message}"
        else:
            message = repr(error)
        super().__init__(f"postgres: {message}")


def _encode(value: Any) -> t.PgValue:
    match value:
        case None:
            return t.PgValue_Null()
        case bool():
            return t.PgValue_Bool(value)
        case int():
            return t.PgValue_Int8(value)
        case str():
            return t.PgValue_Text(value)
        case bytes():
            return t.PgValue_Bytea(value)
        case Int4():
            return t.PgValue_Int4(value.value)
        case Jsonb():
            return t.PgValue_Jsonb(value.value)
    raise TypeError(f"unsupported query parameter: {type(value).__name__}")


def _decode(value: t.PgValue) -> Any:
    # JSON values are returned as their serialized text.
    return None if isinstance(value, t.PgValue_Null) else value.value


async def query(sql: str, *params: Any) -> list[dict[str, Any]]:
    """Run one parameterized statement and return its rows, keyed by column name."""
    try:
        columns, stream, done = await wit_query.query(sql, [_encode(p) for p in params])
    except Err as e:
        raise PostgresError(e.value) from None

    rows = []
    with stream, done:
        while not stream.writer_dropped:
            for row in await stream.read(_ROW_BATCH):
                rows.append(dict(zip(columns, map(_decode, row))))
        # Only now is it known whether every row arrived.
        result = await done.read()
    if isinstance(result, Err):
        raise PostgresError(result.value)
    return rows
