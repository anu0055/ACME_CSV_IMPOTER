"""
Utility helpers for running async coroutines inside Celery workers.
Celery processes are synchronous, so we maintain a dedicated event loop
per worker process and reuse it for every async workload.
"""
from __future__ import annotations

import asyncio
from typing import Awaitable, TypeVar

T = TypeVar("T")

_loop = asyncio.new_event_loop()
asyncio.set_event_loop(_loop)


def run_async(coro: Awaitable[T]) -> T:
    """Execute a coroutine on the dedicated loop."""
    if _loop.is_running():
        future = asyncio.run_coroutine_threadsafe(coro, _loop)
        return future.result()
    return _loop.run_until_complete(coro)

