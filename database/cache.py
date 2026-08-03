from __future__ import annotations

from datetime import datetime, timezone

from core.channel_afk import ChannelVerification
from core.tracker import VoiceSession
from database.models import GuildSettings


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RuntimeCache:
    def __init__(self) -> None:
        self.sessions: dict[tuple[int, int], VoiceSession] = {}
        self.settings: dict[int, GuildSettings] = {}
        #: One outstanding shared verification per (guild_id, channel_id).
        self.channel_verifications: dict[tuple[int, int], ChannelVerification] = {}
        #: message_id -> (guild_id, channel_id), so a button click can find
        #: the verification it belongs to.
        self.channel_verification_messages: dict[int, tuple[int, int]] = {}
        #: When each channel was last checked/resolved, for pacing the next
        #: shared verification independently of any one member's join time.
        self.channel_last_check: dict[tuple[int, int], datetime] = {}

    # ---- sessions ---------------------------------------------------------
    def get_session(self, guild_id: int, user_id: int) -> VoiceSession | None:
        return self.sessions.get((guild_id, user_id))

    def add_session(self, session: VoiceSession) -> None:
        self.sessions[(session.guild_id, session.user_id)] = session

    def remove_session(self, session: VoiceSession) -> None:
        self.sessions.pop((session.guild_id, session.user_id), None)

    def sessions_for_guild(self, guild_id: int) -> list[VoiceSession]:
        return [
            session
            for (g_key, _), session in self.sessions.items()
            if g_key == guild_id
        ]

    def all_sessions(self) -> list[VoiceSession]:
        return list(self.sessions.values())

    # ---- settings ---------------------------------------------------------
    def get_settings(self, guild_id: int) -> GuildSettings | None:
        return self.settings.get(guild_id)

    def set_settings(self, settings: GuildSettings) -> None:
        self.settings[settings.guild_id] = settings

    def drop_settings(self, guild_id: int) -> None:
        self.settings.pop(guild_id, None)

    # ---- channel-wide AFK verification -------------------------------------
    def get_channel_verification(
        self, guild_id: int, channel_id: int
    ) -> ChannelVerification | None:
        return self.channel_verifications.get((guild_id, channel_id))

    def set_channel_verification(self, verification: ChannelVerification) -> None:
        self.channel_verifications[
            (verification.guild_id, verification.channel_id)
        ] = verification

    def clear_channel_verification(self, guild_id: int, channel_id: int) -> None:
        self.channel_verifications.pop((guild_id, channel_id), None)

    def discard_pending_member(
        self, guild_id: int, channel_id: int, user_id: int
    ) -> None:
        verification = self.channel_verifications.get((guild_id, channel_id))
        if verification is None:
            return
        verification.pending.discard(user_id)
        verification.confirmed.discard(user_id)
        verification.all_user_ids.discard(user_id)

    def track_channel_message(
        self, message_id: int, guild_id: int, channel_id: int
    ) -> None:
        self.channel_verification_messages[message_id] = (guild_id, channel_id)

    def resolve_channel_message(self, message_id: int) -> tuple[int, int] | None:
        return self.channel_verification_messages.get(message_id)

    def forget_channel_message(self, message_id: int) -> None:
        self.channel_verification_messages.pop(message_id, None)

    def get_channel_last_check(
        self, guild_id: int, channel_id: int
    ) -> datetime | None:
        return self.channel_last_check.get((guild_id, channel_id))

    def set_channel_last_check(
        self, guild_id: int, channel_id: int, when: datetime
    ) -> None:
        self.channel_last_check[(guild_id, channel_id)] = when

    def purge_stale_channel_verifications(
        self, max_age_seconds: float = 3_600
    ) -> None:
        now = _utcnow()
        stale = [
            key
            for key, verification in self.channel_verifications.items()
            if (now - verification.sent_at).total_seconds() > max_age_seconds
        ]
        for key in stale:
            verification = self.channel_verifications.pop(key, None)
            if verification is not None and verification.message_id is not None:
                self.channel_verification_messages.pop(verification.message_id, None)
