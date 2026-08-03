from __future__ import annotations

import asyncio
import logging

from core.logger import get_logger


class CleanupLoop:
    def __init__(self, bot, interval_seconds: int = 300) -> None:
        self.bot = bot
        self.interval = interval_seconds
        self.logger: logging.Logger = get_logger("cleanup_loop")

    async def run(self) -> None:
        self.logger.info("Cleanup loop started (interval=%ss)", self.interval)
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
                await self._cleanup()
            except Exception as exc:  # noqa: BLE001 - loop must survive
                self.logger.exception("Cleanup pass failed: %s", exc)

    async def _cleanup(self) -> None:
        ended = 0
        for session in list(self.bot.cache.all_sessions()):
            guild = self.bot.get_guild(session.guild_id)
            if guild is None:
                await self.bot.session_service.end_session(session, reason="guild_removed")
                ended += 1
                continue
            member = guild.get_member(session.user_id)
            if member is None or member.voice is None or member.voice.channel is None:
                await self.bot.session_service.end_session(session, reason="cleanup")
                ended += 1

        self.bot.cache.purge_stale_channel_verifications()
        if ended:
            self.logger.info("Cleanup finalised %d stale session(s)", ended)
