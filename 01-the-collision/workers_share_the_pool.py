"""Why the outage happened: in-process workers draw from the WEB pool, and they
all wake at the same cron boundary.

    QueuePool limit of size 3 overflow 5 reached, connection timed out

At :00, four schedulers woke at once, each opening a session, while request
traffic was also borrowing from the same 8 slots. The fix had two halves: bigger
pool (see 00) AND jitter (below).
"""

import asyncio
import random

from app.db.session import AsyncSessionLocal  # the SAME factory get_db() uses

WORKERS = ("ama", "challenge", "marketplace", "daily_token_digest")


async def run_worker(name: str, interval: int = 3600) -> None:
    # DON'T: tick exactly on the hour — every worker fires at :00 and stampedes
    # the shared pool. DO: add jitter so independent jobs spread their borrows.
    await asyncio.sleep(random.uniform(0, 60))  # de-synchronize the herd
    while True:
        async with AsyncSessionLocal() as db:  # borrows from the WEB pool
            await do_tick(name, db)
        await asyncio.sleep(interval)


async def start_background_workers() -> None:
    # Launched in the web process (e.g. FastAPI startup), NOT a separate
    # container — so there is no independent worker pool to size. They compete
    # with HTTP handlers for the same 20 connections/process.
    for name in WORKERS:
        asyncio.create_task(run_worker(name))


async def do_tick(name: str, db) -> None:  # placeholder
    ...
