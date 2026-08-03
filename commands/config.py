from __future__ import annotations

import discord
from discord import app_commands

from utils.permissions import check_administrator
from views.embeds import error_embed
from views.setup_view import SetupState, SetupView


def register(bot) -> None:
    @bot.tree.command(
        name="config",
        description="Edit the current voice monitoring configuration",
    )
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.checks.has_permissions(administrator=True)
    async def config(interaction: discord.Interaction) -> None:
        if not check_administrator(interaction):
            await interaction.response.send_message(
                embed=error_embed("This command is restricted to administrators."),
                ephemeral=True,
            )
            return

        settings = await bot.guild_service.get_settings(interaction.guild_id)
        state = SetupState.from_settings(settings)

        view = SetupView(bot, state)
        embed = view._embed()
        await interaction.response.send_message(
            embed=embed, view=view, ephemeral=True
        )
        view.start_message(await interaction.original_response())
