from __future__ import annotations

from datetime import datetime

import discord

from core.timers import seconds_between
from core.tracker import VoiceSession
from database.models import GuildSettings
from utils.helpers import has_discord_activity, is_ignored


class AfkPolicy:
    @staticmethod
    def skip_reason(
        member: discord.Member, session: VoiceSession, settings: GuildSettings
    ) -> str | None:
        voice = getattr(member, "voice", None)

        if session.channel_id == settings.afk_channel_id:
            return "already in the AFK channel"
        if not settings.is_channel_tracked(session.channel_id):
            return "not in a tracked channel"
        if is_ignored(member, settings):
            return "covered by an ignore rule"
        if voice is not None and voice.self_stream:
            return "currently streaming"
        if has_discord_activity(member):
            return "running a Discord activity"
        if settings.skip_camera and voice is not None and voice.self_video:
            return "camera is enabled"
        return None

    @staticmethod
    def channel_due(
        last_check: datetime | None,
        settings: GuildSettings,
        now: datetime | None = None,
    ) -> bool:
        if last_check is None:
            return True
        return seconds_between(last_check, now) >= settings.afk_interval_seconds

    @staticmethod
    def channel_timed_out(
        sent_at: datetime,
        settings: GuildSettings,
        now: datetime | None = None,
    ) -> bool:
        return seconds_between(sent_at, now) >= settings.verification_timeout_seconds
