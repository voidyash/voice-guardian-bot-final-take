from __future__ import annotations

import enum

import discord
from discord import app_commands

from services.database_service import LEADERBOARD_FIELDS
from utils.constants import (
    LEADERBOARD_PAGE_SIZE,
    MAX_LEADERBOARD_PAGES,
)
from views.embeds import info_embed


class LeaderboardCategory(str, enum.Enum):

    vc_time = "vc_time"
    stream_time = "stream_time"
    activity_time = "activity_time"
    mute_time = "mute_time"
    deafen_time = "deafen_time"
    camera_time = "camera_time"
    afk_time = "afk_time"
    afk_detections = "afk_detections"
    joins = "joins"


class LeaderboardView(discord.ui.View):

    def __init__(
        self,
        bot,
        guild: discord.Guild,
        category: str,
        rows: list[dict],
        page: int = 0,
    ) -> None:
        super().__init__(timeout=300)
        self.bot = bot
        self.guild = guild
        self.category = category
        self.rows = rows
        self.page = page
        self.total_pages = bot.stats_service.pagination(
            len(rows), LEADERBOARD_PAGE_SIZE
        )
        self._build_buttons()

    def _build_buttons(self) -> None:
        self.previous = discord.ui.Button(
            label="Previous", style=discord.ButtonStyle.secondary
        )
        self.next = discord.ui.Button(label="Next", style=discord.ButtonStyle.primary)
        self.previous.callback = self._on_previous
        self.next.callback = self._on_next
        self.add_item(self.previous)
        self.add_item(self.next)
        self._refresh_buttons()

    def _refresh_buttons(self) -> None:
        self.previous.disabled = self.page <= 0
        self.next.disabled = self.page >= self.total_pages - 1

    async def _render(self, interaction: discord.Interaction) -> None:
        self._refresh_buttons()
        embed = self.bot.stats_service.build_leaderboard_embed(
            self.guild, self.category, self.rows, self.page, self.total_pages
        )
        await interaction.response.edit_message(embed=embed, view=self)

    async def _on_previous(self, interaction: discord.Interaction) -> None:
        if self.page > 0:
            self.page -= 1
        await self._render(interaction)

    async def _on_next(self, interaction: discord.Interaction) -> None:
        if self.page < self.total_pages - 1:
            self.page += 1
        await self._render(interaction)


def register(bot) -> None:
    @bot.tree.command(
        name="leaderboard",
        description="Show voice activity leaderboards for this server",
    )
    @app_commands.guild_only()
    @app_commands.describe(
        category="Which leaderboard to display (defaults to total VC time)"
    )
    async def leaderboard(
        interaction: discord.Interaction,
        category: LeaderboardCategory = LeaderboardCategory.vc_time,
    ) -> None:
        guild = interaction.guild
        if guild is None:
            return

        key = category.value
        if key not in LEADERBOARD_FIELDS:
            return

        rows = await bot.stats_service.get_leaderboard_rows(guild.id, key)
        if not rows:
            embed = info_embed(
                "Leaderboard",
                f"No data yet for this category in **{guild.name}**.",
            )
            await interaction.response.send_message(embed=embed)
            return

        total_pages = bot.stats_service.pagination(len(rows), LEADERBOARD_PAGE_SIZE)
        if total_pages > MAX_LEADERBOARD_PAGES:
            rows = rows[: MAX_LEADERBOARD_PAGES * LEADERBOARD_PAGE_SIZE]
            total_pages = MAX_LEADERBOARD_PAGES

        embed = bot.stats_service.build_leaderboard_embed(
            guild, key, rows, 0, total_pages
        )
        view = LeaderboardView(bot, guild, key, rows, page=0)
        await interaction.response.send_message(embed=embed, view=view)
