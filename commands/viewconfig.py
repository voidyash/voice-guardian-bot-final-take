from __future__ import annotations

import discord
from discord import app_commands

from utils.constants import COLOR_PRIMARY
from utils.formatting import format_duration


def register(bot) -> None:
    @bot.tree.command(
        name="viewconfig",
        description="View the current AFK monitoring configuration (read-only)",
    )
    @app_commands.guild_only()
    async def viewconfig(interaction: discord.Interaction) -> None:
        settings = await bot.guild_service.get_settings(interaction.guild_id)
        guild = interaction.guild

        def _channel(channel_id: int | None) -> str:
            if channel_id is None:
                return "Not set"
            channel = guild.get_channel(channel_id) if guild else None
            return f"<#{channel_id}>" if channel else f"`{channel_id}` (deleted)"

        def _channels(ids: list[int], empty_label: str) -> str:
            if not ids:
                return empty_label
            names = []
            for cid in ids:
                channel = guild.get_channel(cid) if guild else None
                names.append(f"<#{cid}>" if channel else f"`{cid}` (deleted)")
            return ", ".join(names)

        def _roles(ids: list[int]) -> str:
            if not ids:
                return "None"
            labels = []
            for rid in ids:
                role = guild.get_role(rid) if guild else None
                labels.append(f"<@&{rid}>" if role else f"`{rid}` (deleted)")
            return ", ".join(labels)

        def _users(ids: list[int]) -> str:
            if not ids:
                return "None"
            return " ".join(f"<@{uid}>" for uid in ids)

        embed = discord.Embed(
            title="Current AFK Configuration",
            color=COLOR_PRIMARY,
            timestamp=discord.utils.utcnow(),
        )
        embed.add_field(
            name="Tracked Channels",
            value=_channels(settings.tracked_channels, "All voice channels"),
            inline=False,
        )
        embed.add_field(
            name="AFK Channel",
            value=_channel(settings.afk_channel_id),
            inline=False,
        )
        embed.add_field(
            name="AFK Interval",
            value=format_duration(settings.afk_interval_seconds),
            inline=True,
        )
        embed.add_field(
            name="Verification Timeout",
            value=format_duration(settings.verification_timeout_seconds),
            inline=True,
        )
        embed.add_field(
            name="Skip Users With Camera On",
            value="Yes" if settings.skip_camera else "No",
            inline=True,
        )
        embed.add_field(
            name="Ignored Roles", value=_roles(settings.ignored_roles), inline=False
        )
        embed.add_field(
            name="Ignored Users", value=_users(settings.ignored_users), inline=False
        )
        embed.add_field(
            name="Ignored Channels",
            value=_channels(settings.ignored_channels, "None"),
            inline=False,
        )
        embed.set_footer(text="Use /config to change these settings")

        await interaction.response.send_message(embed=embed, ephemeral=True)