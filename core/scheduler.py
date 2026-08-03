from __future__ import annotations

import asyncio
import logging
from typing import Any

from core.logger import get_logger
from tasks.afk_loop import AfkLoop
from tasks.cleanup_loop import CleanupLoop
from tasks.sync_loop import SyncLoop


class Scheduler:
    def __init__(self, bot: Any) -> None:
        self.bot = bot
        self.logger: logging.Logger = get_logger("scheduler")
        self._tasks: list[asyncio.Task[Any]] = []

    def start(self) -> None:
        if self._tasks:
            return

        loops = (
            AfkLoop(self.bot, tick_seconds=self.bot.config.afk_loop_tick_seconds),
            SyncLoop(self.bot, interval_seconds=self.bot.config.sync_interval_seconds),
            CleanupLoop(self.bot, interval_seconds=self.bot.config.cleanup_interval_seconds),
        )
        for loop in loops:
            task = asyncio.create_task(loop.run(), name=f"loop:{loop.__class__.__name__}")
            self._tasks.append(task)

        self.logger.info("Scheduler started with %d task(s)", len(self._tasks))

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
        self.logger.info("Scheduler stopped")
