from __future__ import annotations

from discord import Color

# Embed colour palette
COLOR_PRIMARY: Color = Color.from_str("#5865F2")
COLOR_SUCCESS: Color = Color.from_str("#57F287")
COLOR_WARNING: Color = Color.from_str("#FEE75C")
COLOR_DANGER: Color = Color.from_str("#ED4245")
COLOR_INFO: Color = Color.from_str("#00B0F4")

# Defaults
DEFAULT_AFK_INTERVAL_SECONDS: int = 300  # 5 minutes
DEFAULT_VERIFICATION_TIMEOUT_SECONDS: int = 60  # 60 seconds

# Scheduler tuning
SYNC_INTERVAL_SECONDS: int = 45
AFK_LOOP_TICK_SECONDS: int = 15
CLEANUP_INTERVAL_SECONDS: int = 300
CACHE_TTL_SECONDS: int = 3_600

# Leaderboard tuning
LEADERBOARD_PAGE_SIZE: int = 10
LEADERBOARD_FETCH_LIMIT: int = 100
MAX_LEADERBOARD_PAGES: int = 10

# AFK verification button
VERIFY_BUTTON_CUSTOM_ID: str = "afk:verify"
VERIFY_BUTTON_LABEL: str = "I'm Here"
VERIFY_BUTTON_EMOJI: str = "✅"
