from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from core.timers import elapsed_since, seconds_between, utcnow

#: Keys present in every stats payload (in display order).
STAT_KEYS: tuple[str, ...] = (
    "vc",
    "mute",
    "deafen",
    "stream",
    "camera",
    "activity",
    "afk",
)


def empty_committed() -> dict[str, float]:
    return {key: 0.0 for key in STAT_KEYS}


@dataclass
class VoiceSession:
    user_id: int
    guild_id: int
    channel_id: int
    joined_at: datetime

    # Sub-state start instants (``None`` = not currently active)
    mute_started: datetime | None = None
    deafen_started: datetime | None = None
    stream_started: datetime | None = None
    camera_started: datetime | None = None
    activity_started: datetime | None = None
    afk_channel_entered_at: datetime | None = None

    # Accumulated seconds (set only when the sub-state *ends*)
    mute_accum: float = 0.0
    deafen_accum: float = 0.0
    stream_accum: float = 0.0
    camera_accum: float = 0.0
    activity_accum: float = 0.0
    afk_accum: float = 0.0

    # Counters
    afk_detections: int = 0
    vc_switches: int = 0

    # AFK verification bookkeeping
    verification_active: bool = False
    verification_message: Any | None = None
    verification_sent_at: datetime | None = None
    last_afk_check: datetime | None = None

    # Synchronisation bookkeeping
    last_sync: datetime | None = None
    committed: dict[str, float] = field(default_factory=empty_committed)
    committed_detections: int = 0

    # Latest-known metadata, carried through for aggregate writes
    username: str | None = None
    display_name: str | None = None
    avatar_url: str | None = None

    @property
    def key(self) -> tuple[int, int]:
        return (self.guild_id, self.user_id)

    @property
    def session_id(self) -> str:
        return f"{self.guild_id}:{self.user_id}:{self.joined_at.isoformat()}"

    def toggle_mute(self, active: bool, now: datetime | None = None) -> None:
        self._toggle("mute_started", "mute_accum", active, now)

    def toggle_deafen(self, active: bool, now: datetime | None = None) -> None:
        self._toggle("deafen_started", "deafen_accum", active, now)

    def toggle_stream(self, active: bool, now: datetime | None = None) -> None:
        self._toggle("stream_started", "stream_accum", active, now)

    def toggle_camera(self, active: bool, now: datetime | None = None) -> None:
        self._toggle("camera_started", "camera_accum", active, now)

    def toggle_activity(self, active: bool, now: datetime | None = None) -> None:
        self._toggle("activity_started", "activity_accum", active, now)

    def _toggle(
        self,
        started_attr: str,
        accum_attr: str,
        active: bool,
        now: datetime | None,
    ) -> None:
        now = now or utcnow()
        started: datetime | None = getattr(self, started_attr)
        if active and started is None:
            setattr(self, started_attr, now)
        elif not active and started is not None:
            setattr(self, accum_attr, getattr(self, accum_attr) + seconds_between(started, now))
            setattr(self, started_attr, None)

    def enter_afk_channel(self, now: datetime | None = None) -> None:
        if self.afk_channel_entered_at is None:
            self.afk_channel_entered_at = now or utcnow()

    def leave_afk_channel(self, now: datetime | None = None) -> None:
        if self.afk_channel_entered_at is not None:
            self.afk_accum += seconds_between(self.afk_channel_entered_at, now)
            self.afk_channel_entered_at = None


def live_stats(session: VoiceSession, now: datetime | None = None) -> dict[str, float]:
    now = now or utcnow()
    return {
        "vc": seconds_between(session.joined_at, now),
        "mute": elapsed_since(session.mute_started, now) + session.mute_accum,
        "deafen": elapsed_since(session.deafen_started, now) + session.deafen_accum,
        "stream": elapsed_since(session.stream_started, now) + session.stream_accum,
        "camera": elapsed_since(session.camera_started, now) + session.camera_accum,
        "activity": elapsed_since(session.activity_started, now) + session.activity_accum,
        "afk": elapsed_since(session.afk_channel_entered_at, now) + session.afk_accum,
    }
