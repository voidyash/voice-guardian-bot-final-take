from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Awaitable

from core.logger import get_logger
from config import Config
from database.models import AfkLogEntry, ActivityLogEntry, GuildSettings
from database.supabase import create_supabase_client

_MAX_ATTEMPTS = 4
_BASE_DELAY_SECONDS = 1.0
_T = Any

# Column set for the aggregate user stats.
USER_STAT_COLUMNS: tuple[str, ...] = (
    "total_vc_seconds",
    "total_mute_seconds",
    "total_deafen_seconds",
    "total_stream_seconds",
    "total_camera_seconds",
    "total_activity_seconds",
    "total_afk_seconds",
    "total_afk_detections",
    "total_joins",
)

# Field -> column map used by leaderboards.
LEADERBOARD_FIELDS: dict[str, str] = {
    "vc_time": "total_vc_seconds",
    "stream_time": "total_stream_seconds",
    "activity_time": "total_activity_seconds",
    "mute_time": "total_mute_seconds",
    "deafen_time": "total_deafen_seconds",
    "camera_time": "total_camera_seconds",
    "afk_time": "total_afk_seconds",
    "afk_detections": "total_afk_detections",
    "joins": "total_joins",
}


class DatabaseService:
    """Thin, resilient wrapper around the Supabase SDK."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.logger: logging.Logger = get_logger("database")
        self.client = create_supabase_client(config.supabase_url, config.supabase_key)
        self.logger.info(
            "Supabase client initialised for %s", config.supabase_url
        )

    # ---- low level --------------------------------------------------------
    async def _execute(
        self, operation: Callable[[], [Any]], description: str
    ) -> Any:
        last_error: Exception | None = None
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                result = operation()
                return result
            except Exception as exc:  # noqa: BLE001 - logged and retried
                last_error = exc
                self.logger.warning(
                    "%s failed (attempt %d/%d): %s",
                    description,
                    attempt,
                    _MAX_ATTEMPTS,
                    exc,
                )
                if attempt < _MAX_ATTEMPTS:
                    await asyncio.sleep(_BASE_DELAY_SECONDS * (2 ** (attempt - 1)))
        raise last_error  # type: ignore[misc]

    # ---- guild settings ---------------------------------------------------
    async def fetch_guild_settings(self, guild_id: int) -> dict | None:
        response = await self._execute(
            lambda: self.client.table("guild_settings")
            .select("*")
            .eq("guild_id", guild_id)
            .execute(),
            f"fetch_guild_settings({guild_id})",
        )
        data: list[dict] = response.data
        return data[0] if data else None

    async def upsert_guild_settings(self, settings: GuildSettings) -> None:
        await self._execute(
            lambda: self.client.table("guild_settings")
            .upsert(settings.to_row(), on_conflict="guild_id")
            .execute(),
            f"upsert_guild_settings({settings.guild_id})",
        )

    # ---- sessions ---------------------------------------------------------
    async def sync_session(self, row: dict) -> None:
        await self._execute(
            lambda: self.client.table("sessions")
            .upsert(row, on_conflict="session_id")
            .execute(),
            f"sync_session({row.get('session_id')})",
        )

    async def finalize_session(self, row: dict) -> None:
        await self._execute(
            lambda: self.client.table("sessions")
            .upsert(row, on_conflict="session_id")
            .execute(),
            f"finalize_session({row.get('session_id')})",
        )

    async def close_stale_sessions(self, active: set[tuple[int, int]]) -> None:
        response = await self._execute(
            lambda: self.client.table("sessions")
            .select("session_id", "guild_id", "user_id", "joined_at", "duration_seconds")
            .is_("left_at", None)
            .execute(),
            "close_stale_sessions(fetch)",
        )
        updates: list[tuple[str, str]] = []
        for row in response.data:
            if (row["guild_id"], row["user_id"]) not in active:
                try:
                    joined = datetime.fromisoformat(str(row["joined_at"]))
                    left = joined + timedelta(seconds=int(row["duration_seconds"] or 0))
                    left_at = left.isoformat()
                except (ValueError, TypeError):
                    left_at = datetime.now(timezone.utc).isoformat()
                updates.append((row["session_id"], left_at))
        if not updates:
            return

        for session_id, left_at in updates:
            await self._execute(
                lambda sid=session_id, la=left_at: self.client.table("sessions")
                .update({"left_at": la})
                .eq("session_id", sid)
                .execute(),
                "close_stale_sessions(update)",
            )
        self.logger.info("Closed %d stale session(s)", len(updates))

    # ---- aggregate user stats --------------------------------------------
    async def increment_user_stats(
        self,
        *,
        guild_id: int,
        user_id: int,
        deltas: dict[str, float],
        username: str | None = None,
        display_name: str | None = None,
        avatar_url: str | None = None,
    ) -> None:
        params: dict[str, Any] = {
            "p_user_id": user_id,
            "p_guild_id": guild_id,
            "p_username": username,
            "p_display_name": display_name,
            "p_avatar_url": avatar_url,
            "d_vc_seconds": int(deltas.get("vc", 0)),
            "d_mute_seconds": int(deltas.get("mute", 0)),
            "d_deafen_seconds": int(deltas.get("deafen", 0)),
            "d_stream_seconds": int(deltas.get("stream", 0)),
            "d_camera_seconds": int(deltas.get("camera", 0)),
            "d_activity_seconds": int(deltas.get("activity", 0)),
            "d_afk_seconds": int(deltas.get("afk", 0)),
            "d_afk_detections": int(deltas.get("detections", 0)),
            "d_joins": int(deltas.get("joins", 0)),
        }
        await self._execute(
            lambda: self.client.rpc("increment_user_stats", params).execute(),
            f"increment_user_stats({guild_id},{user_id})",
        )

    async def get_user_stats(self, guild_id: int, user_id: int) -> dict | None:
        response = await self._execute(
            lambda: self.client.table("users")
            .select("*")
            .eq("guild_id", guild_id)
            .eq("user_id", user_id)
            .execute(),
            f"get_user_stats({guild_id},{user_id})",
        )
        data: list[dict] = response.data
        return data[0] if data else None

    async def get_leaderboard(
        self, guild_id: int, field: str, limit: int = 100, offset: int = 0
    ) -> list[dict]:
        column = LEADERBOARD_FIELDS[field]
        response = await self._execute(
            lambda: self.client.table("users")
            .select(
                "user_id",
                "username",
                "display_name",
                column,
            )
            .eq("guild_id", guild_id)
            .order(column, desc=True)
            .limit(limit)
            .offset(offset)
            .execute(),
            f"get_leaderboard({guild_id},{field})",
        )
        return list(response.data)

    # ---- logs -------------------------------------------------------------
    async def insert_afk_log(self, entry: AfkLogEntry) -> None:
        await self._execute(
            lambda: self.client.table("afk_logs")
            .insert(entry.to_row())
            .execute(),
            f"insert_afk_log({entry.guild_id},{entry.user_id})",
        )

    async def insert_activity_log(self, entry: ActivityLogEntry) -> None:
        await self._execute(
            lambda: self.client.table("activity_logs")
            .insert(entry.to_row())
            .execute(),
            f"insert_activity_log({entry.guild_id},{entry.user_id})",
        )

    # ---- reset ------------------------------------------------------------
    async def reset_user(self, guild_id: int, user_id: int) -> None:
        await self._execute(
            lambda: self.client.table("users")
            .delete()
            .eq("guild_id", guild_id)
            .eq("user_id", user_id)
            .execute(),
            f"reset_user({guild_id},{user_id})",
        )

    async def reset_guild(self, guild_id: int) -> None:
        tables = ("users", "sessions", "afk_logs", "activity_logs")
        for table in tables:
            await self._execute(
                lambda table=table: self.client.table(table)
                .delete()
                .eq("guild_id", guild_id)
                .execute(),
                f"reset_guild({table},{guild_id})",
            )

    async def reset_all(self) -> None:
        tables = ("users", "sessions", "afk_logs", "activity_logs")
        for table in tables:
            await self._execute(
                lambda table=table: self.client.table(table)
                .delete()
                .neq("guild_id", -1)
                .execute(),
                f"reset_all({table})",
            )

    async def health_check(self) -> bool:
        try:
            self.client.table("guild_settings").select("guild_id").limit(1).execute()
            return True
        except Exception as exc:  # noqa: BLE001
            self.logger.error("Database health check failed: %s", exc)
            return False
