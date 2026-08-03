from __future__ import annotations

import enum
from dataclasses import dataclass, field
from uuid import uuid4

import discord

from database.models import GuildSettings
from utils.constants import (
    COLOR_PRIMARY,
    DEFAULT_AFK_INTERVAL_SECONDS,
    DEFAULT_VERIFICATION_TIMEOUT_SECONDS,
)
from utils.formatting import format_duration
from views.dropdowns import (
    afk_channel_select,
    generic_select,
    nav_button,
    role_select,
    user_select,
    voice_channels_select,
)
from views.modals import IntervalModal, TimeoutModal

_INTERVAL_OPTIONS: list[tuple[str, int]] = [
    ("2 minutes", 120),
    ("5 minutes", 300),
    ("10 minutes", 600),
    ("15 minutes", 900),
    ("30 minutes", 1_800),
    ("1 hour", 3_600),
]

_TIMEOUT_OPTIONS: list[tuple[str, int]] = [
    ("30 seconds", 30),
    ("1 minute", 60),
    ("90 seconds", 90),
    ("2 minutes", 120),
    ("3 minutes", 180),
]


class SetupStep(enum.IntEnum):
    TRACKED = 1
    AFK_CHANNEL = 2
    INTERVAL = 3
    TIMEOUT = 4
    ROLES = 5
    USERS = 6
    CONFIRM = 7


@dataclass
class SetupState:
    guild_id: int
    tracked_channels: list[int] = field(default_factory=list)
    afk_channel_id: int | None = None
    interval_seconds: int = DEFAULT_AFK_INTERVAL_SECONDS
    timeout_seconds: int = DEFAULT_VERIFICATION_TIMEOUT_SECONDS
    skip_camera: bool = False
    ignored_roles: list[int] = field(default_factory=list)
    ignored_users: list[int] = field(default_factory=list)
    ignored_channels: list[int] = field(default_factory=list)

    @classmethod
    def from_settings(cls, settings: GuildSettings) -> "SetupState":
        return cls(
            guild_id=settings.guild_id,
            tracked_channels=list(settings.tracked_channels),
            afk_channel_id=settings.afk_channel_id,
            interval_seconds=settings.afk_interval_seconds,
            timeout_seconds=settings.verification_timeout_seconds,
            skip_camera=settings.skip_camera,
            ignored_roles=list(settings.ignored_roles),
            ignored_users=list(settings.ignored_users),
            ignored_channels=list(settings.ignored_channels),
        )

    def to_settings(self, guild_name: str = "") -> GuildSettings:
        return GuildSettings(
            guild_id=self.guild_id,
            guild_name=guild_name,
            afk_channel_id=self.afk_channel_id,
            afk_interval_seconds=self.interval_seconds,
            verification_timeout_seconds=self.timeout_seconds,
            skip_camera=self.skip_camera,
            tracked_channels=list(self.tracked_channels),
            ignored_channels=list(self.ignored_channels),
            ignored_roles=list(self.ignored_roles),
            ignored_users=list(self.ignored_users),
        )


class SetupView(discord.ui.View):
    """The full setup wizard as a single stateful view."""

    def __init__(self, bot: discord.Client, state: SetupState) -> None:
        super().__init__(timeout=300)
        self.bot = bot
        self.state = state
        self.uid = uuid4().hex[:10]
        self.step = SetupStep.TRACKED
        self.message: discord.Message | None = None
        self._build()

    # ---- component id helpers --------------------------------------------
    def _cid(self, name: str) -> str:
        return f"setup:{self.uid}:{name}"

    # ---- embed ------------------------------------------------------------
    def _embed(self) -> discord.Embed:
        step = self.step
        if step == SetupStep.TRACKED:
            title, body = (
                "Tracked Voice Channels",
                "Select the voice channels the bot should monitor for AFK "
                "activity. Leave empty to monitor **all** voice channels.",
            )
        elif step == SetupStep.AFK_CHANNEL:
            title, body = (
                "AFK Voice Channel",
                "Select the voice channel members will be moved to when they "
                "fail their AFK verification.",
            )
        elif step == SetupStep.INTERVAL:
            title, body = (
                "AFK Interval",
                "Choose how often a member is asked to verify their presence. "
                f"Current: **{format_duration(self.state.interval_seconds)}**.",
            )
        elif step == SetupStep.TIMEOUT:
            title, body = (
                "Verification Timeout",
                "Choose how long a member has to click the 'I'm Here' button "
                "before being moved. "
                f"Current: **{format_duration(self.state.timeout_seconds)}**.",
            )
        elif step == SetupStep.ROLES:
            title, body = (
                "Ignored Roles",
                "Select roles that should be excluded from AFK monitoring.",
            )
        elif step == SetupStep.USERS:
            title, body = (
                "Ignored Users",
                "Select specific users that should be excluded from AFK "
                "monitoring.",
            )
        else:
            title, body = (
                "Confirmation",
                "Review your configuration below, optionally exclude channels, "
                "then press **Save Configuration**.",
            )

        embed = discord.Embed(
            title=f"Step {step.value}/7 — {title}",
            description=body,
            color=COLOR_PRIMARY,
            timestamp=discord.utils.utcnow(),
        )
        embed.set_footer(text="Setup Wizard")
        return embed

    def _summary_embed(self) -> discord.Embed:
        guild = self.bot.get_guild(self.state.guild_id)

        def _channels(ids: list[int]) -> str:
            if not ids:
                return "None"
            names = []
            for cid in ids:
                channel = guild.get_channel(cid) if guild else None
                names.append(f"<#{cid}>" if channel else f"`{cid}` (deleted)")
            return ", ".join(names) if names else "None"

        def _roles(ids: list[int]) -> str:
            if not ids:
                return "None"
            labels = []
            for rid in ids:
                role = guild.get_role(rid) if guild else None
                labels.append(f"<@&{rid}>" if role else f"`{rid}` (deleted)")
            return ", ".join(labels) if labels else "None"

        def _users(ids: list[int]) -> str:
            if not ids:
                return "None"
            return " ".join(f"<@{uid}>" for uid in ids)

        embed = discord.Embed(
            title="Configuration Summary",
            color=COLOR_PRIMARY,
            timestamp=discord.utils.utcnow(),
        )
        embed.add_field(
            name="Tracked Channels",
            value=_channels(self.state.tracked_channels) or "All voice channels",
            inline=False,
        )
        afk = self.state.afk_channel_id
        if afk is None:
            afk_value = "None"
        elif guild and guild.get_channel(afk):
            afk_value = f"<#{afk}>"
        else:
            afk_value = f"`{afk}` (deleted)"
        embed.add_field(name="AFK Channel", value=afk_value, inline=False)
        embed.add_field(
            name="AFK Interval",
            value=format_duration(self.state.interval_seconds),
            inline=True,
        )
        embed.add_field(
            name="Verification Timeout",
            value=format_duration(self.state.timeout_seconds),
            inline=True,
        )
        embed.add_field(
            name="Skip Users With Camera On",
            value="Yes" if self.state.skip_camera else "No",
            inline=True,
        )
        embed.add_field(name="Ignored Roles", value=_roles(self.state.ignored_roles), inline=False)
        embed.add_field(name="Ignored Users", value=_users(self.state.ignored_users), inline=False)
        embed.add_field(
            name="Ignored Channels",
            value=_channels(self.state.ignored_channels),
            inline=False,
        )
        embed.set_footer(text="Setup Wizard")
        return embed

    # ---- component factories ---------------------------------------------
    def _build(self) -> None:
        """Rebuild the view's components for the current step."""
        self.clear_items()
        step = self.step

        if step == SetupStep.TRACKED:
            select = voice_channels_select(
                self._cid("tracked"),
                self._on_tracked,
                placeholder="Select voice channels to monitor",
                min_values=0,
            )
            self.add_item(select)
        elif step == SetupStep.AFK_CHANNEL:
            select = afk_channel_select(
                self._cid("afk"),
                self._on_afk_channel,
            )
            self.add_item(select)
        elif step == SetupStep.INTERVAL:
            self.add_item(self._interval_select())
        elif step == SetupStep.TIMEOUT:
            self.add_item(self._timeout_select())
        elif step == SetupStep.ROLES:
            select = role_select(
                self._cid("roles"),
                self._on_roles,
            )
            self.add_item(select)
        elif step == SetupStep.USERS:
            select = user_select(
                self._cid("users"),
                self._on_users,
            )
            self.add_item(select)
        elif step == SetupStep.CONFIRM:
            excluded = voice_channels_select(
                self._cid("ignored_channels"),
                self._on_ignored_channels,
                placeholder="Excluded channels (optional)",
                min_values=0,
            )
            self.add_item(excluded)
            self.add_item(
                nav_button(
                    "Toggle: Skip Camera",
                    discord.ButtonStyle.secondary,
                    self._cid("toggle_camera"),
                    self._on_toggle_camera,
                )
            )
            self.add_item(
                nav_button(
                    "Save Configuration",
                    discord.ButtonStyle.success,
                    self._cid("save"),
                    self._on_save,
                )
            )

        # Navigation row
        if step != SetupStep.TRACKED:
            self.add_item(
                nav_button(
                    "Back",
                    discord.ButtonStyle.secondary,
                    self._cid("back"),
                    self._on_back,
                )
            )
        if step != SetupStep.CONFIRM:
            self.add_item(
                nav_button(
                    "Next",
                    discord.ButtonStyle.primary,
                    self._cid("next"),
                    self._on_next,
                )
            )
        self.add_item(
            nav_button(
                "Cancel",
                discord.ButtonStyle.danger,
                self._cid("cancel"),
                self._on_cancel,
            )
        )

    def _interval_select(self) -> discord.ui.Select:
        options = [
            discord.SelectOption(
                label=label,
                value=str(value),
                default=(value == self.state.interval_seconds),
            )
            for label, value in _INTERVAL_OPTIONS
        ]
        options.append(
            discord.SelectOption(label="Custom...", value="custom", description="Enter a custom interval")
        )
        return generic_select(
            self._cid("interval"),
            self._on_interval,
            options,
            placeholder="Choose the AFK interval",
        )

    def _timeout_select(self) -> discord.ui.Select:
        options = [
            discord.SelectOption(
                label=label,
                value=str(value),
                default=(value == self.state.timeout_seconds),
            )
            for label, value in _TIMEOUT_OPTIONS
        ]
        options.append(
            discord.SelectOption(label="Custom...", value="custom", description="Enter a custom timeout")
        )
        return generic_select(
            self._cid("timeout"),
            self._on_timeout,
            options,
            placeholder="Choose the verification timeout",
        )

    # ---- interaction handlers --------------------------------------------
    async def _on_tracked(self, interaction: discord.Interaction) -> None:
        self.state.tracked_channels = [int(v) for v in interaction.data.get("values", [])]
        await self._update(interaction)

    async def _on_afk_channel(self, interaction: discord.Interaction) -> None:
        values = interaction.data.get("values", [])
        self.state.afk_channel_id = int(values[0]) if values else None
        await self._update(interaction)

    async def _on_interval(self, interaction: discord.Interaction) -> None:
        value = interaction.data.get("values", [""])[0]
        if value == "custom":
            modal = IntervalModal(self.state.interval_seconds, self._set_interval)
            await interaction.response.send_modal(modal)
            return
        self.state.interval_seconds = int(value)
        await self._update(interaction)

    async def _on_timeout(self, interaction: discord.Interaction) -> None:
        value = interaction.data.get("values", [""])[0]
        if value == "custom":
            modal = TimeoutModal(self.state.timeout_seconds, self._set_timeout)
            await interaction.response.send_modal(modal)
            return
        self.state.timeout_seconds = int(value)
        await self._update(interaction)

    async def _on_roles(self, interaction: discord.Interaction) -> None:
        self.state.ignored_roles = [int(v) for v in interaction.data.get("values", [])]
        await self._update(interaction)

    async def _on_users(self, interaction: discord.Interaction) -> None:
        self.state.ignored_users = [int(v) for v in interaction.data.get("values", [])]
        await self._update(interaction)

    async def _on_ignored_channels(self, interaction: discord.Interaction) -> None:
        self.state.ignored_channels = [int(v) for v in interaction.data.get("values", [])]
        await self._update(interaction)

    async def _on_toggle_camera(self, interaction: discord.Interaction) -> None:
        self.state.skip_camera = not self.state.skip_camera
        await self._update(interaction)

    async def _on_save(self, interaction: discord.Interaction) -> None:
        guild = interaction.guild
        settings = self.state.to_settings(guild.name if guild else "")
        await self.bot.guild_service.save_settings(settings)

        embed = discord.Embed(
            title="Configuration Saved",
            description=(
                "Your voice guardian settings are now live. Use `/config` to "
                "make changes at any time."
            ),
            color=discord.Color.from_str("#57F287"),
            timestamp=discord.utils.utcnow(),
        )
        await interaction.response.edit_message(embed=embed, view=None)
        self._stopped()

    async def _on_back(self, interaction: discord.Interaction) -> None:
        if self.step.value > SetupStep.TRACKED.value:
            self.step = SetupStep(self.step.value - 1)
        await self._update(interaction)

    async def _on_next(self, interaction: discord.Interaction) -> None:
        if self.step.value < SetupStep.CONFIRM.value:
            self.step = SetupStep(self.step.value + 1)
        await self._update(interaction)

    async def _on_cancel(self, interaction: discord.Interaction) -> None:
        embed = discord.Embed(
            title="Setup Cancelled",
            description="No changes were saved.",
            color=discord.Color.from_str("#ED4245"),
            timestamp=discord.utils.utcnow(),
        )
        await interaction.response.edit_message(embed=embed, view=None)
        self._stopped()

    # ---- persistence ------------------------------------------------------
    async def _set_interval(self, value: int) -> None:
        self.state.interval_seconds = value
        await self.refresh()

    async def _set_timeout(self, value: int) -> None:
        self.state.timeout_seconds = value
        await self.refresh()

    async def _update(self, interaction: discord.Interaction) -> None:
        self._build()
        embed = self._summary_embed() if self.step == SetupStep.CONFIRM else self._embed()
        await interaction.response.edit_message(embed=embed, view=self)
        self.message = interaction.message

    async def refresh(self) -> None:
        """Rebuild and edit the stored message (post-modal refresh)."""
        self._build()
        if self.message is None:
            return
        embed = self._summary_embed() if self.step == SetupStep.CONFIRM else self._embed()
        try:
            await self.message.edit(embed=embed, view=self)
        except discord.HTTPException as exc:
            self.bot.logger.warning("Setup refresh failed: %s", exc)

    async def on_timeout(self) -> None:
        """Disable the wizard after it times out."""
        if self.message is not None:
            try:
                await self.message.edit(view=None)
            except discord.HTTPException:
                pass

    def _stopped(self) -> None:
        """Clear the reference to the finished wizard message."""
        self.message = None

    # ---- convenience ------------------------------------------------------
    def start_message(self, message: discord.Message) -> None:
        self.message = message
