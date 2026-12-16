import asyncio
from concurrent.futures import Future, ThreadPoolExecutor


async def safe_shutdown(executor: ThreadPoolExecutor, worker: Future | None,
                        timeout_secs: float = 15) -> None:
    """Stop accepting work and bound the wait for the dedicated loop to exit."""
    executor.shutdown(wait=False)
    if worker is None:
        return
    done, _ = await asyncio.wait([asyncio.wrap_future(worker)], timeout=timeout_secs)
    if done:
        executor.shutdown(wait=True)
        next(iter(done)).result()
    else:
        # Python threads cannot be interrupted forcibly. The manager also
        # waits for cooperative cancellation under its cleanup deadline.
        executor.shutdown(wait=False, cancel_futures=True)
