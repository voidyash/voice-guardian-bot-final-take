from __future__ import annotations

import logging

import discord

from core.logger import get_logger
from core.timers import utcnow
from utils.helpers import has_discord_activity, member_meta


class StartupRecovery:
    def __init__(self, bot) -> None:
        self.bot = bot
        self.logger: logging.Logger = get_logger("startup")

    async def run(self) -> None:
        active_keys: set[tuple[int, int]] = set()
        resumed = 0

        for guild in list(self.bot.guilds):
            settings = await self.bot.guild_service.load_settings(guild.id)
            for channel in list(guild.voice_channels) + list(guild.stage_channels):
                if channel.members is None:
                    continue
                for member in channel.members:
                    if member.bot:
                        continue
                    key = (guild.id, member.id)
                    active_keys.add(key)
                    if self.bot.cache.get_session(guild.id, member.id) is not None:
                        continue

                    meta = member_meta(member)
                    session = await self.bot.session_service.start_session(
                        user_id=member.id,
                        guild_id=guild.id,
                        channel_id=channel.id,
                        muted=bool(member.voice and member.voice.self_mute),
                        deafened=bool(member.voice and member.voice.self_deaf),
                        streaming=bool(member.voice and member.voice.self_stream),
                        camera=bool(member.voice and member.voice.self_video),
                        activity=has_discord_activity(member),
                        username=meta["username"],
                        display_name=meta["display_name"],
                        avatar_url=meta["avatar_url"],
                        joined_at=utcnow(),
                        count_join=False,
                    )
                    if settings.afk_channel_id == channel.id:
                        session.enter_afk_channel()
                    resumed += 1

        # Close crash-orphaned database sessions for users not in voice.
        try:
            await self.bot.db.close_stale_sessions(active_keys)
        except Exception as exc:  # noqa: BLE001 - recovery continues
            self.logger.warning("Stale session cleanup failed: %s", exc)

        # Finalise any cached session whose member is no longer connected.
        ended = 0
        for session in list(self.bot.cache.all_sessions()):
            if (session.guild_id, session.user_id) not in active_keys:
                await self.bot.session_service.end_session(
                    session, reason="startup_recovery"
                )
                ended += 1

        self.logger.info(
            "Startup recovery complete: resumed=%d ended=%d active=%d",
            resumed,
            ended,
            len(active_keys),
        )
