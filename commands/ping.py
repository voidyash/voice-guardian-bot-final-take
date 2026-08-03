from __future__ import annotations

import discord
from discord import app_commands

from core.timers import utcnow
from utils.formatting import format_duration
from views.embeds import info_embed


def register(bot) -> None:
    @bot.tree.command(name="ping", description="Check the bot's latency and uptime")
    @app_commands.guild_only()
    async def ping(interaction: discord.Interaction) -> None:
        latency = round(bot.latency * 1000, 1)
        uptime = format_duration((utcnow() - bot.started_at).total_seconds())
        db_ok = await bot.db.health_check()

        embed = info_embed(
            "Pong",
            (
                f"**Latency:** {latency} ms\n"
                f"**Uptime:** {uptime}\n"
                f"**Database:** {'Online' if db_ok else 'Offline / Degraded'}"
            ),
        )
        await interaction.response.send_message(embed=embed)
