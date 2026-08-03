from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class ChannelVerification:
    guild_id: int
    channel_id: int
    sent_at: datetime
    message_id: int | None
    message: Any | None = None  # discord.Message, kept for cheap in-place edits

    #: Every member this verification was sent for.
    all_user_ids: set[int] = field(default_factory=set)
    #: Members who have not yet clicked "I'm Here".
    pending: set[int] = field(default_factory=set)
    #: Members who have confirmed.
    confirmed: set[int] = field(default_factory=set)
