"""Durable LangGraph execution over NATS KV (``wasmcloud:nats/kv@0.1.4``).

Checkpoints are stored through the host, so a run that dies midway can be
resumed by a later request. Only the async graph methods (``ainvoke``,
``aget_state``, ...) work, and the component needs a wasmCloud host and a NATS
server 2.11 or newer.

Import this after ``wasmchain``.
"""

from wasmchain.durable.checkpointer import WasmNatsSaver
from wasmchain.durable.lease import NatsLease, ThreadBusyError
from wasmchain.durable.run import run_turn
from wasmchain.nats import NatsError

__all__ = ["NatsError", "NatsLease", "ThreadBusyError", "WasmNatsSaver", "run_turn"]
