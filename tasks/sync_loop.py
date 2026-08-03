from __future__ import annotations

import asyncio
import logging

from core.logger import get_logger


class SyncLoop:

    def __init__(self, bot, interval_seconds: int = 45) -> None:
        self.bot = bot
        self.interval = interval_seconds
        self.logger: logging.Logger = get_logger("sync_loop")

    async def run(self) -> None:
        self.logger.info("Sync loop started (interval=%ss)", self.interval)
        while not self.bot._stop_event.is_set():
            try:
                await asyncio.wait_for(
                    self.bot._stop_event.wait(), timeout=self.interval
                )
            except asyncio.TimeoutError:
                pass
            if self.bot._stop_event.is_set():
                break
            try:
                await self._sync_all()
            except Exception as exc:  # noqa: BLE001 - loop must survive
                self.logger.exception("Sync pass failed: %s", exc)

    async def _sync_all(self) -> None:
        sessions = self.bot.cache.all_sessions()
        for session in sessions:
            try:
                await self.bot.session_service.sync(session)
            except Exception as exc:  # noqa: BLE001 - continue others
                self.logger.warning(
                    "Sync failed for session %s: %s", session.session_id, exc
                )
        if sessions:
            self.logger.debug("Synced %d session(s)", len(sessions))
