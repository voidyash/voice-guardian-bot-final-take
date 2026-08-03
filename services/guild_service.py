from __future__ import annotations

import logging

from core.logger import get_logger
from database.cache import RuntimeCache
from database.models import GuildSettings
from services.database_service import DatabaseService


class GuildService:
    def __init__(self, db: DatabaseService, cache: RuntimeCache) -> None:
        self.db = db
        self.cache = cache
        self.logger: logging.Logger = get_logger("guild_service")

    def cached(self, guild_id: int) -> GuildSettings | None:
        return self.cache.get_settings(guild_id)

    async def get_settings(self, guild_id: int) -> GuildSettings:
        cached = self.cache.get_settings(guild_id)
        if cached is not None:
            return cached

        try:
            row = await self.db.fetch_guild_settings(guild_id)
            if row is not None:
                settings = GuildSettings.from_row(row)
            else:
                settings = GuildSettings(guild_id=guild_id)
        except Exception as exc:  # noqa: BLE001 - degrade gracefully
            self.logger.warning(
                "Could not load settings for guild %s: %s", guild_id, exc
            )
            settings = GuildSettings(guild_id=guild_id)

        self.cache.set_settings(settings)
        return settings

    async def load_settings(self, guild_id: int) -> GuildSettings:
        row = None
        try:
            row = await self.db.fetch_guild_settings(guild_id)
        except Exception as exc:  # noqa: BLE001
            self.logger.warning(
                "Fresh load failed for guild %s: %s", guild_id, exc
            )
        settings = (
            GuildSettings.from_row(row)
            if row is not None
            else GuildSettings(guild_id=guild_id)
        )
        self.cache.set_settings(settings)
        return settings

    async def save_settings(self, settings: GuildSettings) -> None:
        try:
            await self.db.upsert_guild_settings(settings)
        except Exception as exc:  # noqa: BLE001 - cache still works
            self.logger.error(
                "Failed to persist settings for guild %s: %s",
                settings.guild_id,
                exc,
            )
        self.cache.set_settings(settings)
        self.logger.info(
            "Settings saved for guild %s (afk_channel=%s, interval=%ss, timeout=%ss)",
            settings.guild_id,
            settings.afk_channel_id,
            settings.afk_interval_seconds,
            settings.verification_timeout_seconds,
        )

    async def reset_settings(self, guild_id: int) -> None:
        defaults = GuildSettings(guild_id=guild_id)
        try:
            await self.db.upsert_guild_settings(defaults)
        except Exception as exc:  # noqa: BLE001
            self.logger.warning(
                "Settings reset failed for guild %s: %s", guild_id, exc
            )
        self.cache.set_settings(defaults)

    def drop(self, guild_id: int) -> None:
        self.cache.drop_settings(guild_id)
