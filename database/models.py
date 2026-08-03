from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from utils.constants import (
    DEFAULT_AFK_INTERVAL_SECONDS,
    DEFAULT_VERIFICATION_TIMEOUT_SECONDS,
)


def _as_int(value: object) -> int:
    return int(value) if value is not None else 0


def _as_int_list(value: object) -> list[int]:
    if not value:
        return []
    return [_as_int(item) for item in value]


def _as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).lower() in {"true", "1", "t", "yes"}


@dataclass
class GuildSettings:

    guild_id: int
    guild_name: str = ""
    afk_channel_id: int | None = None
    afk_interval_seconds: int = DEFAULT_AFK_INTERVAL_SECONDS
    verification_timeout_seconds: int = DEFAULT_VERIFICATION_TIMEOUT_SECONDS
    skip_camera: bool = False
    tracked_channels: list[int] = field(default_factory=list)
    ignored_channels: list[int] = field(default_factory=list)
    ignored_roles: list[int] = field(default_factory=list)
    ignored_users: list[int] = field(default_factory=list)

    @classmethod
    def from_row(cls, row: dict) -> "GuildSettings":
        return cls(
            guild_id=_as_int(row.get("guild_id")),
            guild_name=row.get("guild_name") or "",
            afk_channel_id=_as_int(row["afk_channel_id"]) if row.get("afk_channel_id") else None,
            afk_interval_seconds=_as_int(row.get("afk_interval_seconds"))
            or DEFAULT_AFK_INTERVAL_SECONDS,
            verification_timeout_seconds=_as_int(row.get("verification_timeout_seconds"))
            or DEFAULT_VERIFICATION_TIMEOUT_SECONDS,
            skip_camera=_as_bool(row.get("skip_camera")),
            tracked_channels=_as_int_list(row.get("tracked_channels")),
            ignored_channels=_as_int_list(row.get("ignored_channels")),
            ignored_roles=_as_int_list(row.get("ignored_roles")),
            ignored_users=_as_int_list(row.get("ignored_users")),
        )

    def to_row(self) -> dict:
        return {
            "guild_id": self.guild_id,
            "guild_name": self.guild_name,
            "afk_channel_id": self.afk_channel_id,
            "afk_interval_seconds": self.afk_interval_seconds,
            "verification_timeout_seconds": self.verification_timeout_seconds,
            "skip_camera": self.skip_camera,
            "tracked_channels": self.tracked_channels,
            "ignored_channels": self.ignored_channels,
            "ignored_roles": self.ignored_roles,
            "ignored_users": self.ignored_users,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    def is_channel_tracked(self, channel_id: int) -> bool:
        if self.ignored_channels and channel_id in self.ignored_channels:
            return False
        if not self.tracked_channels:
            return True
        return channel_id in self.tracked_channels


@dataclass
class AfkLogEntry:
    guild_id: int
    user_id: int
    channel_id: int
    afk_channel_id: int | None = None
    responded: bool = False
    outcome: str = ""

    def to_row(self) -> dict:
        return {
            "guild_id": self.guild_id,
            "user_id": self.user_id,
            "channel_id": self.channel_id,
            "afk_channel_id": self.afk_channel_id,
            "responded": self.responded,
            "outcome": self.outcome,
        }


@dataclass
class ActivityLogEntry:
    guild_id: int
    user_id: int
    event_type: str
    detail: str = ""

    def to_row(self) -> dict:
        return {
            "guild_id": self.guild_id,
            "user_id": self.user_id,
            "event_type": self.event_type,
            "detail": self.detail,
        }
