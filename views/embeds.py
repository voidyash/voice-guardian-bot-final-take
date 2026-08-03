from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import discord

from utils.constants import (
    COLOR_DANGER,
    COLOR_INFO,
    COLOR_PRIMARY,
    COLOR_SUCCESS,
    COLOR_WARNING,
)


def _timestamped(**kwargs: Any) -> discord.Embed:
    embed = discord.Embed(timestamp=datetime.now(timezone.utc), **kwargs)
    return embed


def base_embed(
    title: str,
    description: str = "",
    color: discord.Color = COLOR_PRIMARY,
) -> discord.Embed:
    return _timestamped(title=title, description=description, color=color)


def success_embed(message: str) -> discord.Embed:
    return _timestamped(
        title="Success", description=message, color=COLOR_SUCCESS
    )


def error_embed(message: str) -> discord.Embed:
    return _timestamped(title="Error", description=message, color=COLOR_DANGER)


def warning_embed(message: str) -> discord.Embed:
    return _timestamped(title="Warning", description=message, color=COLOR_WARNING)


def info_embed(title: str, message: str) -> discord.Embed:
    return _timestamped(title=title, description=message, color=COLOR_INFO)
