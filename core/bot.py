from __future__ import annotations

import asyncio
import logging

import discord
from discord.ext import commands as dcommands

from commands import config as config_cmd
from commands import leaderboard as leaderboard_cmd
from commands import ping as ping_cmd
from commands import reset as reset_cmd
from commands import setup as setup_cmd
from commands import stats as stats_cmd
from commands import viewconfig as viewconfig_cmd
from config import Config
from core import events
from core.afk import AfkPolicy
from core.logger import get_logger
from core.scheduler import Scheduler
from core.startup import StartupRecovery
from core.timers import utcnow
from database.cache import RuntimeCache
from services.afk_service import AfkService
from services.database_service import DatabaseService
from services.guild_service import GuildService
from services.session_service import SessionService
from services.stats_service import StatsService
from services.voice_service import VoiceService
from views.afk_button import AfkVerificationView


class GuardianBot(dcommands.Bot):
    def __init__(self, config: Config) -> None:
        intents = discord.Intents.default()
        intents.message_content = False
        intents.members = True
        intents.presences = config.presence_intent

        super().__init__(
            command_prefix="!",
            intents=intents,
            help_command=None,
            allowed_mentions=discord.AllowedMentions(
                everyone=False, users=True, roles=False
            ),
        )

        self.config = config
        self.logger: logging.Logger = get_logger("bot")
        self.started_at = utcnow()
        self._started = False
        self._stop_event = asyncio.Event()

        # Core state
        self.cache = RuntimeCache()

        # Services
        self.db = DatabaseService(config)
        self.guild_service = GuildService(self.db, self.cache)
        self.session_service = SessionService(self.cache, self.db)
        self.voice_service = VoiceService(
            self.session_service, self.guild_service, self.cache, self.db
        )
        self.stats_service = StatsService(self.db)
        self.policy = AfkPolicy()
        self.afk_service = AfkService(self)
        self.scheduler = Scheduler(self)
        self.startup = StartupRecovery(self)

        # Persistent view (registered in setup_hook)
        self.afk_view = AfkVerificationView(self)

        # Wire events and commands
        events.register(self)
        for module in (
            ping_cmd,
            setup_cmd,
            config_cmd,
            viewconfig_cmd,
            stats_cmd,
            leaderboard_cmd,
            reset_cmd,
        ):
            module.register(self)

    @property
    def uptime(self) -> float:
        return (utcnow() - self.started_at).total_seconds()

    async def setup_hook(self) -> None:
        self.add_view(self.afk_view)
        await self.tree.sync()
        self.logger.info("Persistent AFK view registered and commands synced")

    async def close(self) -> None:
        self.logger.info("Shutting down…")
        await self.scheduler.stop()
        await self._finalize_all_sessions()
        await super().close()

    async def _finalize_all_sessions(self) -> None:
        """Persist every active session before exit."""
        sessions = list(self.cache.all_sessions())
        for session in sessions:
            try:
                await self.session_service.end_session(session, reason="shutdown")
            except Exception as exc:  # noqa: BLE001 - shutdown must complete
                self.logger.warning(
                    "Could not finalise session %s on shutdown: %s",
                    session.session_id,
                    exc,
                )
        self.logger.info("Finalised %d session(s) on shutdown", len(sessions))
