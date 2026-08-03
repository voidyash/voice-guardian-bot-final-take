from __future__ import annotations

import asyncio
import logging

from core.logger import get_logger


class AfkLoop:
    def __init__(self, bot, tick_seconds: int = 15) -> None:
        self.bot = bot
        self.tick = tick_seconds
        self.logger: logging.Logger = get_logger("afk_loop")

    async def run(self) -> None:
        self.logger.info("AFK loop started (tick=%ss)", self.tick)
        while not self.bot._stop_event.is_set():
            # asyncio.Event.wait() takes no timeout argument -- it only
            # resolves on set(). wait_for() gives us "wake up after `tick`
            # seconds, or sooner if shutdown is requested" without that
            # TypeError killing the task on the very first iteration.
            try:
                await asyncio.wait_for(self.bot._stop_event.wait(), timeout=self.tick)
            except asyncio.TimeoutError:
                pass
            if self.bot._stop_event.is_set():
                break
            try:
                await self._sweep()
            except Exception as exc:  # noqa: BLE001 - loop must survive
                self.logger.exception("AFK sweep failed: %s", exc)

    async def _sweep(self) -> None:
        for guild in list(self.bot.guilds):
            settings = await self.bot.guild_service.get_settings(guild.id)
            await self.bot.afk_service.process_guild(guild, settings)
