from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from core.logger import get_logger
from core.timers import utcnow
from core.tracker import STAT_KEYS, VoiceSession, empty_committed, live_stats
from database.cache import RuntimeCache
from database.models import ActivityLogEntry
from services.database_service import DatabaseService


class SessionService:
    def __init__(self, cache: RuntimeCache, db: DatabaseService) -> None:
        self.cache = cache
        self.db = db
        self.logger: logging.Logger = get_logger("session_service")

    async def start_session(
        self,
        *,
        user_id: int,
        guild_id: int,
        channel_id: int,
        muted: bool = False,
        deafened: bool = False,
        streaming: bool = False,
        camera: bool = False,
        activity: bool = False,
        username: str | None = None,
        display_name: str | None = None,
        avatar_url: str | None = None,
        joined_at: datetime | None = None,
        count_join: bool = True,
    ) -> VoiceSession:
        now = joined_at or utcnow()
        session = VoiceSession(
            user_id=user_id,
            guild_id=guild_id,
            channel_id=channel_id,
            joined_at=now,
            username=username,
            display_name=display_name,
            avatar_url=avatar_url,
        )
        # Capture initial sub-states so the very first event is precise.
        if muted:
            session.toggle_mute(True, now)
        if deafened:
            session.toggle_deafen(True, now)
        if streaming:
            session.toggle_stream(True, now)
        if camera:
            session.toggle_camera(True, now)
        if activity:
            session.toggle_activity(True, now)

        session.last_afk_check = now
        session.last_sync = now
        session.committed = empty_committed()
        self.cache.add_session(session)

        if count_join:
            try:
                await self.db.increment_user_stats(
                    guild_id=guild_id,
                    user_id=user_id,
                    deltas={"joins": 1},
                    username=username,
                    display_name=display_name,
                    avatar_url=avatar_url,
                )
            except Exception as exc:  # noqa: BLE001 - tracking continues offline
                self.logger.warning(
                    "Join increment failed for %s in %s: %s",
                    user_id,
                    guild_id,
                    exc,
                )
        self.logger.info(
            "Session started: guild=%s user=%s channel=%s",
            guild_id,
            user_id,
            channel_id,
        )
        return session

    def get(self, guild_id: int, user_id: int) -> VoiceSession | None:
        return self.cache.get_session(guild_id, user_id)

    def move(self, session: VoiceSession, new_channel_id: int) -> None:
        if session.channel_id != new_channel_id:
            session.channel_id = new_channel_id
            session.vc_switches += 1
            self.logger.debug(
                "Session moved: guild=%s user=%s channel=%s",
                session.guild_id,
                session.user_id,
                new_channel_id,
            )

    def _compute_deltas(
        self,
        session: VoiceSession,
        *,
        now: datetime,
    ) -> tuple[dict[str, float], dict[str, float]]:
        live = live_stats(session, now)
        deltas: dict[str, float] = {}
        for key in STAT_KEYS:
            delta = live[key] - session.committed.get(key, 0.0)
            if delta > 0.0001:
                deltas[key] = delta
        detections = session.afk_detections - session.committed_detections
        if detections > 0:
            deltas["detections"] = float(detections)
        return deltas, live

    def _advance_watermark(self, session: VoiceSession, live: dict[str, float]) -> None:
        for key in STAT_KEYS:
            session.committed[key] = live[key]
        session.committed_detections = session.afk_detections

    async def sync(self, session: VoiceSession, *, now: datetime | None = None) -> None:
        if self.cache.get_session(session.guild_id, session.user_id) is not session:
            return
        now = now or utcnow()
        deltas, live = self._compute_deltas(session, now=now)
        if deltas:
            await self.db.increment_user_stats(
                guild_id=session.guild_id,
                user_id=session.user_id,
                deltas=deltas,
                username=session.username,
                display_name=session.display_name,
                avatar_url=session.avatar_url,
            )
        self._advance_watermark(session, live)
        row = self._session_row(session, live, left_at=None)
        await self.db.sync_session(row)
        session.last_sync = now
        self.logger.debug("Synced session %s", session.session_id)

    async def end_session(
        self,
        session: VoiceSession,
        *,
        reason: str = "leave",
        now: datetime | None = None,
    ) -> None:
        now = now or utcnow()

        # Close any sub-state still running so totals are exact.
        session.toggle_mute(False, now)
        session.toggle_deafen(False, now)
        session.toggle_stream(False, now)
        session.toggle_camera(False, now)
        session.toggle_activity(False, now)
        session.leave_afk_channel(now)

        deltas, live = self._compute_deltas(session, now=now)
        if deltas:
            await self.db.increment_user_stats(
                guild_id=session.guild_id,
                user_id=session.user_id,
                deltas=deltas,
                username=session.username,
                display_name=session.display_name,
                avatar_url=session.avatar_url,
            )
        self._advance_watermark(session, live)

        row = self._session_row(session, live, left_at=now)
        await self.db.finalize_session(row)

        await self.db.insert_activity_log(
            ActivityLogEntry(
                guild_id=session.guild_id,
                user_id=session.user_id,
                event_type="vc_leave",
                detail=reason,
            )
        )

        await self._cleanup_verification(session)
        self.cache.remove_session(session)
        self.logger.info(
            "Session ended: guild=%s user=%s reason=%s duration=%ss",
            session.guild_id,
            session.user_id,
            reason,
            int(live["vc"]),
        )

    def _session_row(
        self,
        session: VoiceSession,
        live: dict[str, float],
        *,
        left_at: datetime | None,
    ) -> dict[str, Any]:
        return {
            "session_id": session.session_id,
            "guild_id": session.guild_id,
            "user_id": session.user_id,
            "channel_id": session.channel_id,
            "joined_at": session.joined_at.isoformat(),
            "left_at": left_at.isoformat() if left_at else None,
            "duration_seconds": int(live["vc"]),
            "mute_seconds": int(live["mute"]),
            "deafen_seconds": int(live["deafen"]),
            "stream_seconds": int(live["stream"]),
            "camera_seconds": int(live["camera"]),
            "activity_seconds": int(live["activity"]),
            "afk_seconds": int(live["afk"]),
            "afk_detections": session.afk_detections,
            "vc_switches": session.vc_switches,
        }

    async def _cleanup_verification(self, session: VoiceSession) -> None:
        if session.verification_active:
            self.cache.discard_pending_member(
                session.guild_id, session.channel_id, session.user_id
            )
        session.verification_active = False
        session.verification_message = None
        session.verification_sent_at = None
