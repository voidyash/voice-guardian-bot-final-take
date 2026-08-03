from __future__ import annotations

from typing import Any

import discord

from database.models import GuildSettings


def has_discord_activity(member: discord.Member) -> bool:
    for activity in member.activities:
        if not isinstance(activity, discord.Activity):
            continue
        if activity.type == discord.ActivityType.playing and getattr(
            activity, "url", None
        ):
            return True
    return False


def is_ignored(member: discord.Member, settings: GuildSettings) -> bool:
    if settings.ignored_users and member.id in settings.ignored_users:
        return True
    if settings.ignored_roles:
        member_role_ids = {role.id for role in member.roles}
        if member_role_ids.intersection(settings.ignored_roles):
            return True
    return False


def member_meta(member: discord.Member) -> dict[str, Any]:
    return {
        "username": member.name or str(member),
        "display_name": member.display_name or member.name or str(member),
        "avatar_url": member.display_avatar.url if member.display_avatar else None,
    }
