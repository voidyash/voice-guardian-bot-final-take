from __future__ import annotations

from typing import Any, Callable

import discord


def _attach(
    item: discord.ui.Item,
    callback: Callable[[discord.Interaction], Any],
) -> discord.ui.Item:
    item.callback = callback  # type: ignore[attr-defined]
    return item


def voice_channels_select(
    custom_id: str,
    callback: Callable[[discord.Interaction], Any],
    *,
    placeholder: str,
    min_values: int = 1,
    max_values: int = 25,
) -> discord.ui.ChannelSelect:
    select = discord.ui.ChannelSelect(
        custom_id=custom_id,
        channel_types=[discord.ChannelType.voice],
        placeholder=placeholder,
        min_values=min_values,
        max_values=max_values,
    )
    return _attach(select, callback)  # type: ignore[return-value]


def afk_channel_select(
    custom_id: str,
    callback: Callable[[discord.Interaction], Any],
    *,
    placeholder: str = "Select the AFK voice channel",
) -> discord.ui.ChannelSelect:
    select = discord.ui.ChannelSelect(
        custom_id=custom_id,
        channel_types=[discord.ChannelType.voice],
        placeholder=placeholder,
        min_values=1,
        max_values=1,
    )
    return _attach(select, callback)  # type: ignore[return-value]


def role_select(
    custom_id: str,
    callback: Callable[[discord.Interaction], Any],
    *,
    placeholder: str = "Select roles to ignore",
    max_values: int = 25,
) -> discord.ui.RoleSelect:
    select = discord.ui.RoleSelect(
        custom_id=custom_id,
        placeholder=placeholder,
        min_values=0,
        max_values=max_values,
    )
    return _attach(select, callback)  # type: ignore[return-value]


def user_select(
    custom_id: str,
    callback: Callable[[discord.Interaction], Any],
    *,
    placeholder: str = "Select users to ignore",
    max_values: int = 25,
) -> discord.ui.UserSelect:
    select = discord.ui.UserSelect(
        custom_id=custom_id,
        placeholder=placeholder,
        min_values=0,
        max_values=max_values,
    )
    return _attach(select, callback)  # type: ignore[return-value]


def generic_select(
    custom_id: str,
    callback: Callable[[discord.Interaction], Any],
    options: list[discord.SelectOption],
    *,
    placeholder: str,
) -> discord.ui.Select:
    select = discord.ui.Select(
        custom_id=custom_id,
        placeholder=placeholder,
        min_values=1,
        max_values=1,
        options=options,
    )
    return _attach(select, callback)  # type: ignore[return-value]


def nav_button(
    label: str,
    style: discord.ButtonStyle,
    custom_id: str,
    callback: Callable[[discord.Interaction], Any],
    *,
    disabled: bool = False,
) -> discord.ui.Button:
    button = discord.ui.Button(
        label=label, style=style, custom_id=custom_id, disabled=disabled
    )
    return _attach(button, callback)  # type: ignore[return-value]
