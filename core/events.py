from __future__ import annotations

import logging
from typing import Any

import discord
from discord import app_commands

from core.logger import get_logger
from views.embeds import error_embed


def register(bot) -> None:
    logger: logging.Logger = get_logger("events")

    @bot.event
    async def on_ready() -> None:
        if bot._started:
            return
        bot._started = True
        guild_count = len(bot.guilds)
        member_count = sum(len(guild.members) for guild in bot.guilds)
        logger.info(
            "Logged in as %s (id=%s) — %d guild(s), ~%d members",
            bot.user,
            bot.user.id if bot.user else "?",
            guild_count,
            member_count,
        )
        try:
            await bot.startup.run()
        except Exception as exc:  # noqa: BLE001 - never block readiness
            logger.exception("Startup recovery failed: %s", exc)
        bot.scheduler.start()

    @bot.event
    async def on_guild_join(guild: discord.Guild) -> None:
        await bot.guild_service.get_settings(guild.id)
        logger.info("Joined guild %s (%s)", guild.name, guild.id)

    @bot.event
    async def on_guild_remove(guild: discord.Guild) -> None:
        for session in list(bot.cache.sessions_for_guild(guild.id)):
            try:
                await bot.session_service.end_session(session, reason="guild_removed")
            except Exception as exc:  # noqa: BLE001 - continue
                logger.warning("Could not finalise session on guild leave: %s", exc)
        bot.guild_service.drop(guild.id)
        logger.info("Left guild %s (%s)", guild.name, guild.id)

    @bot.event
    async def on_voice_state_update(
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        try:
            await bot.voice_service.handle_voice_state(member, before, after)
        except Exception as exc:  # noqa: BLE001 - never drop events
            logger.exception(
                "Voice state handler error for %s: %s",
                getattr(member, "id", "?"),
                exc,
            )

    @bot.event
    async def on_presence_update(
        before: discord.Member, after: discord.Member
    ) -> None:
        try:
            await bot.voice_service.handle_presence_update(after)
        except Exception as exc:  # noqa: BLE001 - never drop events
            logger.warning(
                "Presence handler error for %s: %s",
                getattr(after, "id", "?"),
                exc,
            )

    @bot.event
    async def on_disconnect() -> None:
        logger.warning("Disconnected from the Discord gateway")

    @bot.event
    async def on_resumed() -> None:
        logger.info("Reconnected to the Discord gateway")

    @bot.event
    async def on_error(event: str, *args: Any, **kwargs: Any) -> None:
        logger.exception("Unhandled error in event '%s'", event)

    @bot.tree.error
    async def on_app_command_error(
        interaction: discord.Interaction, error: app_commands.AppCommandError
    ) -> None:
        if isinstance(error, app_commands.MissingPermissions):
            message = "You need the **Administrator** permission to use this command."
        elif isinstance(error, app_commands.CommandOnCooldown):
            message = f"Command on cooldown. Try again in {error.retry_after:.0f}s."
        elif isinstance(error, app_commands.errors.NotOwner):
            message = "This command is reserved for the bot owner."
        elif isinstance(error, app_commands.CommandInvokeError):
            logger.exception("Command %s failed: %s", interaction.command, error)
            message = "Something went wrong while running that command."
        else:
            message = str(error) or "An unknown error occurred."
            logger.error("Command error: %s", error)

        embed = error_embed(message)
        try:
            if interaction.response.is_done():
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)
        except discord.HTTPException:
            pass
