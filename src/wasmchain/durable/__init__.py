"""Durable LangGraph execution over ``wasmcloud:postgres@0.2.0``.

Checkpoints are stored in Postgres through the host, so a run that dies midway
can be resumed by a later request. Apply ``schema.sql`` to the database first.
Only the async graph methods (``ainvoke``, ``aget_state``, ...) work, and the
component needs a wasmCloud host.

Import this after ``wasmchain``.
"""

from wasmchain.durable.checkpointer import WasmPostgresSaver
from wasmchain.durable.lease import Lease, ThreadBusyError, thread_lease
from wasmchain.durable.postgres import PostgresError
from wasmchain.durable.run import run_turn

__all__ = ["Lease", "PostgresError", "ThreadBusyError", "WasmPostgresSaver", "run_turn",
           "thread_lease"]
