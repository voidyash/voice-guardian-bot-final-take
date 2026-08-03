from __future__ import annotations

import enum
from typing import Optional

import discord
from discord import app_commands

from utils.permissions import check_administrator
from views.embeds import error_embed, success_embed, warning_embed


class ResetTarget(str, enum.Enum):
    user = "user"
    guild = "guild"
    all = "all"


class ConfirmView(discord.ui.View):
    def __init__(self, on_confirm) -> None:
        super().__init__(timeout=60)
        self.on_confirm = on_confirm

    @discord.ui.button(
        label="Confirm", style=discord.ButtonStyle.danger, custom_id="reset:confirm"
    )
    async def confirm(
        self, interaction: discord.Interaction, _button: discord.ui.Button
    ) -> None:
        await self.on_confirm(interaction)

    @discord.ui.button(
        label="Cancel", style=discord.ButtonStyle.secondary, custom_id="reset:cancel"
    )
    async def cancel(
        self, interaction: discord.Interaction, _button: discord.ui.Button
    ) -> None:
        embed = error_embed("Reset cancelled. No data was changed.")
        await interaction.response.edit_message(embed=embed, view=None)


def register(bot) -> None:
    @bot.tree.command(
        name="reset",
        description="Reset voice statistics (user, guild, or everything)",
    )
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(
        target="What to reset",
        member="The member to reset when target is 'user'",
    )
    async def reset(
        interaction: discord.Interaction,
        target: ResetTarget,
        member: Optional[discord.Member] = None,
    ) -> None:
        if not check_administrator(interaction):
            await interaction.response.send_message(
                embed=error_embed("This command is restricted to administrators."),
                ephemeral=True,
            )
            return

        guild = interaction.guild
        if guild is None:
            return

        if target == ResetTarget.user and member is None:
            await interaction.response.send_message(
                embed=warning_embed(
                    "Please specify a member to reset: `/reset user <member>`."
                ),
                ephemeral=True,
            )
            return

        if target == ResetTarget.user:
            description = (
                f"This will permanently erase **{member.display_name}**'s "
                "voice statistics in this server. This cannot be undone."
            )
            action = "user"
        elif target == ResetTarget.guild:
            description = (
                "This will permanently erase **all** voice statistics, sessions "
                "and logs for this server. This cannot be undone."
            )
            action = "guild"
        else:
            description = (
                "This will permanently erase **every** voice statistic, session "
                "and log across **all servers** the bot tracks. This cannot be undone."
            )
            action = "all"

        embed = discord.Embed(
            title="Confirm Reset",
            description=description,
            color=discord.Color.from_str("#ED4245"),
            timestamp=discord.utils.utcnow(),
        )
        view = ConfirmView(on_confirm=make_confirm(bot, interaction, action, member))
        await interaction.response.send_message(embed=embed, view=view)


def make_confirm(bot, interaction, action: str, member: Optional[discord.Member]):
    async def on_confirm(confirm_interaction: discord.Interaction) -> None:
        await confirm_interaction.response.defer(ephemeral=True)
        try:
            if action == "user":
                await bot.db.reset_user(interaction.guild_id, member.id)
                message = f"Reset statistics for **{member.display_name}**."
            elif action == "guild":
                await bot.db.reset_guild(interaction.guild_id)
                message = "Reset all statistics for this server."
            else:
                await bot.db.reset_all()
                message = "Reset all statistics across every server."
        except Exception as exc:  # noqa: BLE001 - surface failure to admin
            bot.logger.exception("Reset failed: %s", exc)
            await confirm_interaction.followup.send(
                embed=error_embed("Reset failed. See the logs for details."),
                ephemeral=True,
            )
            return

        embed = success_embed(message)
        try:
            await confirm_interaction.edit_original_response(embed=embed, view=None)
        except discord.HTTPException:
            await confirm_interaction.followup.send(embed=embed, ephemeral=True)

    return on_confirm
