import asyncio
import concurrent.futures
from typing import Any, Coroutine, TypeVar

T = TypeVar("T")


def run_async_safe(coro: Coroutine[Any, Any, T]) -> T:
    """Safely executes an asynchronous coroutine from synchronous contexts.

    If an event loop is already running in the current thread, executes
    the coroutine inside a separate thread worker with its own event loop.
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is None:
        return asyncio.run(coro)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            return executor.submit(asyncio.run, coro).result()
