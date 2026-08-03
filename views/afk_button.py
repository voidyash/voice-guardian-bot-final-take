from __future__ import annotations

import discord

from utils.constants import (
    VERIFY_BUTTON_CUSTOM_ID,
    VERIFY_BUTTON_EMOJI,
    VERIFY_BUTTON_LABEL,
)


class AfkVerificationView(discord.ui.View):
    def __init__(self, bot: discord.Client) -> None:
        super().__init__(timeout=None)
        self.bot = bot

    @discord.ui.button(
        label=VERIFY_BUTTON_LABEL,
        emoji=VERIFY_BUTTON_EMOJI,
        style=discord.ButtonStyle.success,
        custom_id=VERIFY_BUTTON_CUSTOM_ID,
    )
    async def verify(self, interaction: discord.Interaction, _button: discord.ui.Button) -> None:
        await self.bot.afk_service.handle_verification_click(interaction)
