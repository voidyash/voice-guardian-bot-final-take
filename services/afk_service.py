from __future__ import annotations

import logging
from typing import Any

import discord

from core.afk import AfkPolicy
from core.channel_afk import ChannelVerification
from core.logger import get_logger
from core.timers import utcnow
from core.tracker import VoiceSession
from database.models import AfkLogEntry, ActivityLogEntry, GuildSettings
from services.database_service import DatabaseService
from utils.formatting import format_duration
from utils.permissions import can_move_members, can_send_in


class AfkService:
    def __init__(self, bot: Any) -> None:
        self.bot = bot
        self.cache = bot.cache
        self.db: DatabaseService = bot.db
        self.sessions = bot.session_service
        self.logger: logging.Logger = get_logger("afk_service")
        self.policy = AfkPolicy()

    # ---- per-guild cycle --------------------------------------------------
    async def process_guild(
        self, guild: discord.Guild, settings: GuildSettings
    ) -> None:
        if settings.afk_channel_id is None and not settings.tracked_channels:
            # No AFK channel configured; nothing to enforce.
            return

        by_channel: dict[int, list[VoiceSession]] = {}
        for session in list(self.cache.sessions_for_guild(guild.id)):
            by_channel.setdefault(session.channel_id, []).append(session)

        for channel_id, sessions in by_channel.items():
            try:
                await self._process_channel(guild, channel_id, sessions, settings)
            except Exception as exc:  # noqa: BLE001 - never break the loop
                self.logger.warning(
                    "AFK sweep error for channel %s in %s: %s",
                    channel_id,
                    guild.id,
                    exc,
                )

    async def _process_channel(
        self,
        guild: discord.Guild,
        channel_id: int,
        sessions: list[VoiceSession],
        settings: GuildSettings,
    ) -> None:
        now = utcnow()
        verification = self.cache.get_channel_verification(guild.id, channel_id)

        if verification is not None:
            if self.policy.channel_timed_out(verification.sent_at, settings, now):
                await self._resolve_timeout(guild, sessions, settings, verification)
            # Otherwise we're still waiting on responses; nothing to do.
            return

        eligible: list[tuple[discord.Member, VoiceSession]] = []
        for session in sessions:
            member = guild.get_member(session.user_id)
            if member is None:
                continue
            reason = self.policy.skip_reason(member, session, settings)
            if reason is not None:
                session.last_afk_check = now
                continue
            eligible.append((member, session))

        if not eligible:
            return

        last_check = self.cache.get_channel_last_check(guild.id, channel_id)
        if not self.policy.channel_due(last_check, settings, now):
            return

        await self._send_verification(guild, channel_id, eligible, settings, now)

    # ---- sending ------------------------------------------------------
    async def _send_verification(
        self,
        guild: discord.Guild,
        channel_id: int,
        eligible: list[tuple[discord.Member, VoiceSession]],
        settings: GuildSettings,
        now: Any,
    ) -> None:
        channel = guild.get_channel(channel_id)
        if channel is None:
            return
        if not can_send_in(channel):
            self.logger.warning(
                "Cannot send AFK verification in guild %s channel %s", guild.id, channel_id
            )
            self.cache.set_channel_last_check(guild.id, channel_id, now)
            return

        members = [member for member, _ in eligible]
        embed = self._verification_embed(members, settings)
        mentions = " ".join(member.mention for member in members)
        try:
            message = await channel.send(
                content=f"{mentions} — you've been inactive.",
                embed=embed,
                view=self.bot.afk_view,
            )
        except discord.Forbidden:
            self.logger.warning(
                "No permission to send AFK verification in guild %s channel %s",
                guild.id,
                channel_id,
            )
            self.cache.set_channel_last_check(guild.id, channel_id, now)
            return

        user_ids = {member.id for member in members}
        verification = ChannelVerification(
            guild_id=guild.id,
            channel_id=channel_id,
            sent_at=now,
            message_id=message.id,
            message=message,
            all_user_ids=set(user_ids),
            pending=set(user_ids),
        )
        self.cache.set_channel_verification(verification)
        self.cache.track_channel_message(message.id, guild.id, channel_id)

        for member, session in eligible:
            session.verification_active = True
            session.verification_message = message
            session.verification_sent_at = now
            session.last_afk_check = now
            await self.db.insert_afk_log(
                AfkLogEntry(
                    guild_id=guild.id,
                    user_id=member.id,
                    channel_id=channel_id,
                    afk_channel_id=settings.afk_channel_id,
                    responded=False,
                    outcome="verification_sent",
                )
            )

        self.logger.info(
            "AFK verification sent: guild=%s channel=%s members=%d",
            guild.id,
            channel_id,
            len(members),
        )

    @staticmethod
    def _verification_embed(
        members: list[discord.Member], settings: GuildSettings
    ) -> discord.Embed:
        embed = discord.Embed(
            title="AFK Check",
            description=(
                "Everyone tagged above has been inactive in this voice "
                "channel. Click the button below to confirm you're still here."
            ),
            color=discord.Color.from_str("#9B59B6"),
            timestamp=utcnow(),
        )
        embed.add_field(
            name="Response Time",
            value=f"You have **{format_duration(settings.verification_timeout_seconds)}** to respond.",
            inline=False,
        )
        waiting_on = ", ".join(member.mention for member in members) or "—"
        embed.add_field(name="Waiting on", value=waiting_on, inline=False)
        return embed

    # ---- button click -----------------------------------------------------
    async def handle_verification_click(self, interaction: discord.Interaction) -> None:
        message = getattr(interaction, "message", None)
        guild = getattr(interaction, "guild", None)
        if message is None or guild is None:
            await self._respond_ephemeral(interaction, "Verification unavailable.")
            return

        key = self.cache.resolve_channel_message(message.id)
        if key is None:
            await self._respond_ephemeral(
                interaction, "This verification is no longer valid."
            )
            return

        verification = self.cache.get_channel_verification(*key)
        if verification is None:
            await self._respond_ephemeral(
                interaction, "This verification is no longer valid."
            )
            return

        user_id = interaction.user.id
        if user_id not in verification.all_user_ids:
            await self._respond_ephemeral(
                interaction, "You weren't part of this AFK check."
            )
            return
        if user_id not in verification.pending:
            await self._respond_ephemeral(interaction, "You've already confirmed.")
            return

        verification.pending.discard(user_id)
        verification.confirmed.add(user_id)

        session = self.cache.get_session(guild.id, user_id)
        if session is not None:
            session.verification_active = False
            session.verification_message = None
            session.verification_sent_at = None
            session.last_afk_check = utcnow()
            await self.db.insert_afk_log(
                AfkLogEntry(
                    guild_id=guild.id,
                    user_id=user_id,
                    channel_id=key[1],
                    responded=True,
                    outcome="confirmed",
                )
            )
            await self.db.insert_activity_log(
                ActivityLogEntry(
                    guild_id=guild.id,
                    user_id=user_id,
                    event_type="afk_responded",
                )
            )
            self.logger.info("AFK verification confirmed: user=%s", user_id)

        if verification.pending:
            embed = self._pending_embed(guild, verification, message)
            try:
                await interaction.response.edit_message(embed=embed)
            except discord.HTTPException:
                await self._respond_ephemeral(interaction, "You're marked as here.")
            return

        # Everyone confirmed — close the cycle out early instead of waiting
        # for the timeout to notice nobody is left pending.
        try:
            await interaction.response.edit_message(
                content="Everyone confirmed they're here.",
                embed=self._done_embed(),
                view=None,
            )
        except discord.HTTPException:
            await self._respond_ephemeral(interaction, "You're marked as here.")
        self.cache.clear_channel_verification(*key)
        self.cache.forget_channel_message(message.id)
        self.cache.set_channel_last_check(*key, utcnow())

    def _pending_embed(
        self,
        guild: discord.Guild,
        verification: ChannelVerification,
        message: discord.Message,
    ) -> discord.Embed:
        base = message.embeds[0] if message.embeds else discord.Embed()
        embed = discord.Embed(
            title="AFK Check",
            description=base.description
            or "Click the button below to confirm you're still here.",
            color=discord.Color.from_str("#9B59B6"),
            timestamp=utcnow(),
        )
        for field in base.fields:
            if field.name == "Response Time":
                embed.add_field(name=field.name, value=field.value, inline=False)
        embed.add_field(
            name="Confirmed",
            value=self._mention_list(guild, verification.confirmed),
            inline=False,
        )
        embed.add_field(
            name="Still waiting on",
            value=self._mention_list(guild, verification.pending),
            inline=False,
        )
        return embed

    @staticmethod
    def _done_embed() -> discord.Embed:
        return discord.Embed(
            title="AFK Check Complete",
            description="Everyone confirmed they're here.",
            color=discord.Color.from_str("#57F287"),
            timestamp=utcnow(),
        )

    @staticmethod
    def _mention_list(guild: discord.Guild, user_ids: set[int]) -> str:
        if not user_ids:
            return "—"
        names = []
        for user_id in user_ids:
            member = guild.get_member(user_id)
            names.append(member.mention if member else f"<@{user_id}>")
        return ", ".join(names)

    # ---- timeout ------------------------------------------------------
    async def _resolve_timeout(
        self,
        guild: discord.Guild,
        sessions: list[VoiceSession],
        settings: GuildSettings,
        verification: ChannelVerification,
    ) -> None:
        session_by_user = {s.user_id: s for s in sessions}
        moved = 0

        for user_id in list(verification.pending):
            member = guild.get_member(user_id)
            session = session_by_user.get(user_id)
            if member is None or session is None:
                continue
            if await self._move_member_to_afk(guild, member, session, settings):
                moved += 1

        message = verification.message
        if message is not None:
            try:
                await message.edit(content="AFK check finished.", view=None)
            except discord.HTTPException:
                pass

        for user_id in verification.all_user_ids:
            session = session_by_user.get(user_id)
            if session is not None:
                session.verification_active = False
                session.verification_message = None
                session.verification_sent_at = None
                session.last_afk_check = utcnow()

        if verification.message_id is not None:
            self.cache.forget_channel_message(verification.message_id)
        self.cache.clear_channel_verification(guild.id, verification.channel_id)
        self.cache.set_channel_last_check(guild.id, verification.channel_id, utcnow())

        self.logger.info(
            "AFK timeout resolved: guild=%s channel=%s moved=%d",
            guild.id,
            verification.channel_id,
            moved,
        )

    async def _move_member_to_afk(
        self,
        guild: discord.Guild,
        member: discord.Member,
        session: VoiceSession,
        settings: GuildSettings,
    ) -> bool:
        if settings.afk_channel_id is None:
            return False

        # They may have already left this channel (or voice entirely) since
        # the verification was sent; don't try to move someone who isn't
        # there to be moved.
        voice = getattr(member, "voice", None)
        if (
            voice is None
            or voice.channel is None
            or voice.channel.id != session.channel_id
        ):
            return False

        afk_channel = guild.get_channel(settings.afk_channel_id)
        if afk_channel is None or not isinstance(afk_channel, discord.VoiceChannel):
            self.logger.warning(
                "AFK channel %s not found/valid in guild %s",
                settings.afk_channel_id,
                guild.id,
            )
            return False

        if not can_move_members(afk_channel):
            self.logger.warning(
                "Missing Move Members permission in guild %s", guild.id
            )
            return False

        try:
            await member.move_to(afk_channel)
        except discord.Forbidden:
            self.logger.warning(
                "Forbidden to move %s to AFK channel in %s", member.id, guild.id
            )
            return False
        except discord.HTTPException as exc:
            self.logger.error("Failed to move %s to AFK: %s", member.id, exc)
            return False

        session.afk_detections += 1
        session.enter_afk_channel(utcnow())

        await self.db.insert_afk_log(
            AfkLogEntry(
                guild_id=guild.id,
                user_id=member.id,
                channel_id=session.channel_id,
                afk_channel_id=settings.afk_channel_id,
                responded=False,
                outcome="moved_to_afk",
            )
        )
        await self.db.insert_activity_log(
            ActivityLogEntry(
                guild_id=guild.id,
                user_id=member.id,
                event_type="afk_moved",
                detail=str(settings.afk_channel_id),
            )
        )
        await self.sessions.sync(session)

        self.logger.info(
            "AFK timeout: moved %s to %s in guild %s",
            member.id,
            afk_channel.name,
            guild.id,
        )
        return True

    # ---- misc -------------------------------------------------------------
    async def _respond_ephemeral(
        self, interaction: discord.Interaction, text: str
    ) -> None:
        if interaction.response.is_done():
            return
        try:
            await interaction.response.send_message(text, ephemeral=True)
        except discord.HTTPException:
            pass
