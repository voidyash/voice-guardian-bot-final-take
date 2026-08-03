from __future__ import annotations

from typing import Any, Callable

import discord

from utils.formatting import format_duration
from utils.validators import ValidationError, parse_positive_int


class IntervalModal(discord.ui.Modal, title="Set AFK Interval"):
    seconds = discord.ui.TextInput(
        label="Interval (seconds)",
        placeholder="300",
        min_length=1,
        max_length=6,
        required=True,
    )

    def __init__(self, current: int, on_value: Callable[[int], Any]) -> None:
        super().__init__()
        self.current = current
        self.on_value = on_value
        self.seconds.default = str(current)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        try:
            value = parse_positive_int(self.seconds.value, max_value=86_400)
        except ValidationError as exc:
            await interaction.response.send_message(
                f"Invalid interval: {exc}", ephemeral=True
            )
            return
        await interaction.response.send_message(
            f"AFK interval set to **{format_duration(value)}**.",
            ephemeral=True,
        )
        await self.on_value(value)


class TimeoutModal(discord.ui.Modal, title="Set Verification Timeout"):
    seconds = discord.ui.TextInput(
        label="Timeout (seconds)",
        placeholder="60",
        min_length=1,
        max_length=4,
        required=True,
    )

    def __init__(self, current: int, on_value: Callable[[int], Any]) -> None:
        super().__init__()
        self.current = current
        self.on_value = on_value
        self.seconds.default = str(current)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        try:
            value = parse_positive_int(self.seconds.value, max_value=600)
        except ValidationError as exc:
            await interaction.response.send_message(
                f"Invalid timeout: {exc}", ephemeral=True
            )
            return
        await interaction.response.send_message(
            f"Verification timeout set to **{format_duration(value)}**.",
            ephemeral=True,
        )
        await self.on_value(value)
