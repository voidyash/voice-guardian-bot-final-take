from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import discord

from core.logger import get_logger
from core.tracker import STAT_KEYS, VoiceSession, live_stats
from services.database_service import DatabaseService, LEADERBOARD_FIELDS
from utils.constants import (
    LEADERBOARD_FETCH_LIMIT,
    LEADERBOARD_PAGE_SIZE,
)
from utils.formatting import format_duration, format_relative

# Stat key -> aggregate column mapping used to merge live session deltas.
_STAT_COLUMNS: dict[str, str] = {
    "vc": "total_vc_seconds",
    "mute": "total_mute_seconds",
    "deafen": "total_deafen_seconds",
    "stream": "total_stream_seconds",
    "camera": "total_camera_seconds",
    "activity": "total_activity_seconds",
    "afk": "total_afk_seconds",
}

_FIELD_TITLES: dict[str, str] = {
    "vc_time": "Most VC Time",
    "stream_time": "Most Stream Time",
    "activity_time": "Most Activity Time",
    "mute_time": "Most Muted Time",
    "deafen_time": "Most Deafened Time",
    "camera_time": "Most Camera Time",
    "afk_time": "Most AFK Time",
    "afk_detections": "Most AFK Detections",
    "joins": "Most Joins",
}

_COLUMN_FORMATTERS: dict[str, Any] = {
    "total_vc_seconds": format_duration,
    "total_stream_seconds": format_duration,
    "total_activity_seconds": format_duration,
    "total_mute_seconds": format_duration,
    "total_deafen_seconds": format_duration,
    "total_camera_seconds": format_duration,
    "total_afk_seconds": format_duration,
    "total_afk_detections": lambda v: f"{int(v):,}",
    "total_joins": lambda v: f"{int(v):,}",
}


def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        parsed = datetime.fromisoformat(str(value))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except ValueError:
        return None


class StatsService:
    def __init__(self, db: DatabaseService) -> None:
        self.db = db
        self.logger: logging.Logger = get_logger("stats_service")

    @property
    def fields(self) -> dict[str, str]:
        return _FIELD_TITLES

    async def get_user_stats(self, guild: discord.Guild, user: discord.Member) -> dict | None:
        try:
            return await self.db.get_user_stats(guild.id, user.id)
        except Exception as exc:  # noqa: BLE001 - stats degrade gracefully
            self.logger.error("Failed to load stats for %s: %s", user.id, exc)
            return None

    def build_stats_embed(
        self,
        guild: discord.Guild,
        user: discord.Member | discord.User,
        row: dict | None,
        session: VoiceSession | None = None,
    ) -> discord.Embed:
        embed = discord.Embed(
            title=f"Voice Statistics {user.display_name}",
            description=(
                f"Detailed voice activity for {user.mention} in **{guild.name}**."
            ),
            color=discord.Color.from_str("#131FA5"),
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_author(name=user.display_name, icon_url=user.display_avatar.url)
        embed.set_thumbnail(url=user.display_avatar.url)

        merged = dict(row or {})
        deltas = self._session_deltas(session)
        for key, column in _STAT_COLUMNS.items():
            merged[column] = (merged.get(column, 0) or 0) + deltas.get(key, 0.0)
        if "detections" in deltas:
            merged["total_afk_detections"] = (
                (merged.get("total_afk_detections", 0) or 0)
                + deltas["detections"]
            )

        if not merged:
            embed.description += "\n\nNo statistics recorded yet."
            embed.set_footer(text="Voice Guardian")
            return embed

        def _value(column: str) -> str:
            raw = merged.get(column, 0) or 0
            formatter = _COLUMN_FORMATTERS.get(column, lambda v: f"{v:,}")
            return formatter(raw)

        embed.add_field(name="Total VC", value=_value("total_vc_seconds"), inline=True)
        embed.add_field(name="Muted", value=_value("total_mute_seconds"), inline=True)
        embed.add_field(name="Deafened", value=_value("total_deafen_seconds"), inline=True)
        embed.add_field(name="Streaming", value=_value("total_stream_seconds"), inline=True)
        embed.add_field(name="Camera", value=_value("total_camera_seconds"), inline=True)
        embed.add_field(name="Activities", value=_value("total_activity_seconds"), inline=True)
        embed.add_field(name="AFK", value=_value("total_afk_seconds"), inline=True)
        embed.add_field(name="AFK Detections", value=_value("total_afk_detections"), inline=True)
        embed.add_field(name="Joins", value=_value("total_joins"), inline=True)

        first_joined = _parse_dt(merged.get("first_joined_at"))
        last_seen = _parse_dt(merged.get("last_seen_at"))
        if first_joined:
            embed.add_field(
                name="First Joined",
                value=f"{first_joined.strftime('%b %d, %Y')}",
                inline=True,
            )
        if last_seen:
            embed.add_field(
                name="Last Seen",
                value=format_relative(
                    (datetime.now(timezone.utc) - last_seen).total_seconds()
                ),
                inline=True,
            )

        embed.set_footer(text="Voice Guardian")
        return embed

    def _session_deltas(
        self, session: VoiceSession | None, now: datetime | None = None
    ) -> dict[str, float]:
        if session is None:
            return {}
        live = live_stats(session, now or datetime.now(timezone.utc))
        deltas: dict[str, float] = {}
        for key in STAT_KEYS:
            delta = live[key] - session.committed.get(key, 0.0)
            if delta > 0.0001:
                deltas[key] = delta
        detections = session.afk_detections - session.committed_detections
        if detections > 0:
            deltas["detections"] = float(detections)
        return deltas

    async def get_leaderboard_rows(
        self, guild_id: int, field: str, limit: int = LEADERBOARD_FETCH_LIMIT
    ) -> list[dict]:
        if field not in LEADERBOARD_FIELDS:
            return []
        try:
            return await self.db.get_leaderboard(
                guild_id, field, limit=min(limit, LEADERBOARD_FETCH_LIMIT)
            )
        except Exception as exc:  # noqa: BLE001 - leaderboard degrades
            self.logger.error("Failed to load leaderboard %s: %s", field, exc)
            return []

    def build_leaderboard_embed(
        self,
        guild: discord.Guild,
        field: str,
        rows: list[dict],
        page: int,
        total_pages: int,
    ) -> discord.Embed:
        title = _FIELD_TITLES.get(field, "Leaderboard")
        column = LEADERBOARD_FIELDS.get(field, "total_vc_seconds")
        start = page * LEADERBOARD_PAGE_SIZE
        page_rows = rows[start : start + LEADERBOARD_PAGE_SIZE]

        embed = discord.Embed(
            title=f"{title}",
            description=f"Top voice activity in **{guild.name}**.",
            color=discord.Color.from_str("#FEE75C"),
            timestamp=datetime.now(timezone.utc),
        )

        if not page_rows:
            embed.description = "No data yet for this category."
        else:
            formatter = _COLUMN_FORMATTERS.get(column, lambda v: f"{v:,}")
            lines: list[str] = []
            for index, row in enumerate(page_rows, start=start + 1):
                label = row.get("display_name") or row.get("username") or "Unknown"
                value = row.get(column, 0) or 0
                lines.append(f"`{index:>3}.` **{label}** — {formatter(value)}")
            embed.description += "\n\n" + "\n".join(lines)

        embed.set_footer(
            text=f"Page {page + 1} of {max(1, total_pages)} • Voice Guardian"
        )
        return embed

    def pagination(self, row_count: int, page_size: int = LEADERBOARD_PAGE_SIZE) -> int:
        return max(1, -(-row_count // page_size))
