from __future__ import annotations

import logging

import discord

from core.logger import get_logger
from core.timers import utcnow
from database.cache import RuntimeCache
from database.models import ActivityLogEntry
from services.database_service import DatabaseService
from services.guild_service import GuildService
from services.session_service import SessionService
from utils.helpers import has_discord_activity, member_meta


class VoiceService:
    def __init__(
        self,
        session_service: SessionService,
        guild_service: GuildService,
        cache: RuntimeCache,
        db: DatabaseService,
    ) -> None:
        self.sessions = session_service
        self.guilds = guild_service
        self.cache = cache
        self.db = db
        self.logger: logging.Logger = get_logger("voice_service")

    async def handle_voice_state(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        guild = getattr(member, "guild", None)
        if guild is None:
            return
        if getattr(member, "bot", False):
            return

        before_channel = before.channel
        after_channel = after.channel
        session = self.cache.get_session(guild.id, member.id)

        if before_channel is None and after_channel is not None:
            await self._handle_join(guild, member, after)
        elif before_channel is not None and after_channel is None:
            await self._handle_leave(guild, member)
        elif (
            before_channel is not None
            and after_channel is not None
            and before_channel.id != after_channel.id
        ):
            await self._handle_move(guild, member, after_channel.id)

        # Sub-state toggles only make sense while the member is connected.
        session = self.cache.get_session(guild.id, member.id)
        if session is None or after_channel is None or before_channel is None:
            return
        await self._handle_toggles(session, before, after, member)

    async def handle_presence_update(self, member: discord.Member) -> None:
        guild = getattr(member, "guild", None)
        if guild is None:
            return
        session = self.cache.get_session(guild.id, member.id)
        if session is None:
            return
        session.toggle_activity(has_discord_activity(member), utcnow())

    async def _handle_join(
        self,
        guild: discord.Guild,
        member: discord.Member,
        after: discord.VoiceState,
    ) -> None:
        existing = self.cache.get_session(guild.id, member.id)
        if existing is not None:
            self.logger.warning(
                "Duplicate join detected for %s in %s; finalising stale session",
                member.id,
                guild.id,
            )
            await self.sessions.end_session(existing, reason="duplicate_join")

        meta = member_meta(member)
        session = await self.sessions.start_session(
            user_id=member.id,
            guild_id=guild.id,
            channel_id=after.channel.id,
            muted=bool(after.self_mute),
            deafened=bool(after.self_deaf),
            streaming=bool(after.self_stream),
            camera=bool(after.self_video),
            activity=has_discord_activity(member),
            username=meta["username"],
            display_name=meta["display_name"],
            avatar_url=meta["avatar_url"],
        )

        settings = await self.guilds.get_settings(guild.id)
        if settings.afk_channel_id == after.channel.id:
            session.enter_afk_channel()

        await self.db.insert_activity_log(
            ActivityLogEntry(
                guild_id=guild.id,
                user_id=member.id,
                event_type="vc_join",
                detail=str(after.channel.id),
            )
        )

    async def _handle_leave(self, guild: discord.Guild, member: discord.Member) -> None:
        session = self.cache.get_session(guild.id, member.id)
        if session is None:
            return
        await self.sessions.end_session(session, reason="leave")

    async def _handle_move(
        self,
        guild: discord.Guild,
        member: discord.Member,
        new_channel_id: int,
    ) -> None:
        settings = await self.guilds.get_settings(guild.id)
        session = self.cache.get_session(guild.id, member.id)

        if session is not None:
            if settings.afk_channel_id == new_channel_id:
                session.enter_afk_channel(utcnow())
            else:
                session.leave_afk_channel(utcnow())
            self.sessions.move(session, new_channel_id)
            await self.sessions.sync(session)
        else:
            # Recovery fallback: member moved without a tracked session.
            member_now = member.voice
            if member_now is not None:
                meta = member_meta(member)
                await self.sessions.start_session(
                    user_id=member.id,
                    guild_id=guild.id,
                    channel_id=new_channel_id,
                    muted=bool(member_now.self_mute),
                    deafened=bool(member_now.self_deaf),
                    streaming=bool(member_now.self_stream),
                    camera=bool(member_now.self_video),
                    activity=has_discord_activity(member),
                    username=meta["username"],
                    display_name=meta["display_name"],
                    avatar_url=meta["avatar_url"],
                    count_join=False,
                )

        await self.db.insert_activity_log(
            ActivityLogEntry(
                guild_id=guild.id,
                user_id=member.id,
                event_type="vc_move",
                detail=str(new_channel_id),
            )
        )

    async def _handle_toggles(
        self,
        session,
        before: discord.VoiceState,
        after: discord.VoiceState,
        member: discord.Member,
    ) -> None:
        now = utcnow()

        if before.self_mute != after.self_mute:
            session.toggle_mute(bool(after.self_mute), now)
        if before.self_deaf != after.self_deaf:
            session.toggle_deafen(bool(after.self_deaf), now)
        if before.self_stream != after.self_stream:
            session.toggle_stream(bool(after.self_stream), now)
        if before.self_video != after.self_video:
            session.toggle_camera(bool(after.self_video), now)

        before_active = has_discord_activity(member) if before.channel else False
        after_active = has_discord_activity(member)
        if before_active != after_active:
            session.toggle_activity(after_active, now)
