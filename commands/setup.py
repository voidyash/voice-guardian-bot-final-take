from __future__ import annotations

import discord
from discord import app_commands

from utils.permissions import check_administrator
from views.embeds import error_embed
from views.setup_view import SetupState, SetupView


def register(bot) -> None:
    @bot.tree.command(
        name="setup",
        description="Open the interactive setup wizard to configure voice monitoring",
    )
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.checks.has_permissions(administrator=True)
    async def setup(interaction: discord.Interaction) -> None:
        if not check_administrator(interaction):
            await interaction.response.send_message(
                embed=error_embed("This command is restricted to administrators."),
                ephemeral=True,
            )
            return
        state = SetupState(guild_id=interaction.guild_id)
        await _launch(bot, interaction, state)


async def _launch(
    bot, interaction: discord.Interaction, state: SetupState
) -> None:
    view = SetupView(bot, state)
    embed = view._embed()
    await interaction.response.send_message(
        embed=embed, view=view, ephemeral=True
    )
    view.start_message(await interaction.original_response())
