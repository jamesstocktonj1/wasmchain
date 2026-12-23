"""Fill the gaps in componentize-py's asyncio event loop that LangChain hits.

Its loop implements little beyond tasks and futures, and the guest has no
threads. :func:`install` adds:

* ``run_in_executor``: runs the function inline (LangChain/LangGraph use it for
  synchronous steps, which therefore block and must not do HTTP);
* ``call_later``/``call_at``/``time``: timers for ``asyncio.sleep`` (e.g. retry
  backoff), backed by ``wasi:clocks``. A cancelled timer still keeps the request
  task alive until it expires;
* ``call_soon`` without an explicit context (used by anyio).
"""

import asyncio
import contextvars
import time

import componentize_py_async_support

from wit.imports.wasi.clocks_v0_3 import monotonic_clock


def install() -> None:
    loop_class = type(componentize_py_async_support._loop)
    call_soon = loop_class.call_soon

    def call_soon_in_context(self, callback, *args, context=None):
        return call_soon(self, callback, *args, context=context or contextvars.copy_context())

    def run_in_executor(self, executor, func, *args):
        future = self.create_future()
        try:
            future.set_result(func(*args))
        except Exception as e:  # noqa: BLE001 - delivered to the awaiter
            future.set_exception(e)
        return future

    def call_later(self, delay, callback, *args, context=None):
        handle = asyncio.TimerHandle(self.time() + delay, callback, args, self,
                                     context or contextvars.copy_context())

        async def timer():
            await monotonic_clock.wait_for(max(0, int(delay * 1_000_000_000)))
            if not handle.cancelled():
                handle._run()

        componentize_py_async_support.spawn(timer())
        return handle

    def call_at(self, when, callback, *args, context=None):
        return call_later(self, when - self.time(), callback, *args, context=context)

    loop_class.call_soon = call_soon_in_context
    loop_class.run_in_executor = run_in_executor
    loop_class.call_later = call_later
    loop_class.call_at = call_at
    loop_class.time = lambda self: time.monotonic()
    loop_class._timer_handle_cancelled = lambda self, handle: None
