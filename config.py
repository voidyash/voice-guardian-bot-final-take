from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Map of accepted LOG_LEVEL strings to their integer weight.  Anything else
# falls back to INFO.
_VALID_LOG_LEVELS: frozenset[str] = frozenset(
    {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
)


class ConfigError(RuntimeError):
    """Raised when the environment configuration is incomplete or invalid."""


@dataclass(frozen=True)
class Config:
    discord_token: str
    supabase_url: str
    supabase_key: str
    log_level: str = "INFO"
    log_dir: str = "logs"
    presence_intent: bool = True
    sync_interval_seconds: int = 45
    afk_loop_tick_seconds: int = 15
    cleanup_interval_seconds: int = 300

    @classmethod
    def from_env(cls, env: os.Mapping[str, str] | None = None) -> "Config":
        load_dotenv(Path(__file__).resolve().parent / ".env")

        def _get(name: str) -> str:
            value = os.environ.get(name, "").strip()
            if not value:
                raise ConfigError(
                    f"Missing required environment variable '{name}'. "
                    f"Copy .env.example to .env and fill it in."
                )
            return value

        token: str = _get("DISCORD_TOKEN")
        url: str = _get("SUPABASE_URL").rstrip("/")
        key: str = _get("SUPABASE_KEY")

        log_level: str = os.environ.get("LOG_LEVEL", "INFO").strip().upper()
        if log_level not in _VALID_LOG_LEVELS:
            log_level = "INFO"

        presence: bool = os.environ.get("PRESENCE_INTENT", "true").strip().lower() in {
            "1", "true", "yes", "on"
        }

        try:
            sync_interval: int = int(
                os.environ.get("SYNC_INTERVAL_SECONDS", "45").strip()
            )
            afk_tick: int = int(
                os.environ.get("AFK_LOOP_TICK_SECONDS", "15").strip()
            )
            cleanup_interval: int = int(
                os.environ.get("CLEANUP_INTERVAL_SECONDS", "300").strip()
            )
        except ValueError as exc:  # pragma: no cover - trivial guard
            raise ConfigError(f"Invalid numeric environment value: {exc}") from exc

        return cls(
            discord_token=token,
            supabase_url=url,
            supabase_key=key,
            log_level=log_level,
            presence_intent=presence,
            sync_interval_seconds=max(30, sync_interval),
            afk_loop_tick_seconds=max(10, min(afk_tick, 60)),
            cleanup_interval_seconds=max(60, cleanup_interval),
        )
