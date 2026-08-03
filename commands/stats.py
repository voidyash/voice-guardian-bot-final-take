from __future__ import annotations

from typing import Optional

import discord
from discord import app_commands

from views.embeds import info_embed


def register(bot) -> None:
    @bot.tree.command(
        name="stats",
        description="View detailed voice statistics for a member",
    )
    @app_commands.guild_only()
    @app_commands.describe(
        member="The member to inspect (defaults to yourself)"
    )
    async def stats(
        interaction: discord.Interaction,
        member: Optional[discord.Member] = None,
    ) -> None:
        target = member or interaction.user
        guild = interaction.guild
        if guild is None:
            return

        row = await bot.stats_service.get_user_stats(guild, target)
        session = bot.cache.get_session(guild.id, target.id)
        if row is None and session is None:
            embed = info_embed(
                "No Statistics",
                f"{target.mention} has no recorded voice activity in **{guild.name}** yet.",
            )
        else:
            embed = bot.stats_service.build_stats_embed(
                guild, target, row, session=session
            )
        await interaction.response.send_message(embed=embed)
