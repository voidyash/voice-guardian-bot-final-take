from __future__ import annotations

import discord


def is_administrator(member: discord.Member | discord.User | None) -> bool:
    if isinstance(member, discord.Member):
        return member.guild_permissions.administrator
    return False


def check_administrator(interaction: discord.Interaction) -> bool:
    member: discord.Member | discord.User | None = getattr(
        interaction, "user", None
    ) or getattr(interaction, "member", None)
    return is_administrator(member)


def can_send_in(channel: discord.abc.Messageable) -> bool:
    guild = getattr(channel, "guild", None)
    if guild is None or guild.me is None:
        return True
    try:
        perms = channel.permissions_for(guild.me)
    except Exception:
        return True
    return perms.read_messages and perms.send_messages


def can_move_members(channel: discord.abc.GuildChannel) -> bool:
    guild = getattr(channel, "guild", None)
    if guild is None or guild.me is None:
        return False
    return guild.me.guild_permissions.move_members
