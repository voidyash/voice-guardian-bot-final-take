from __future__ import annotations


def format_duration(seconds: float) -> str:
    total = max(0, int(seconds))
    days, rem = divmod(total, 86_400)
    hours, rem = divmod(rem, 3_600)
    minutes, secs = divmod(rem, 60)

    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if not parts or secs:
        parts.append(f"{secs}s")
    return " ".join(parts)


def format_relative(seconds: float) -> str:
    total = max(0, int(seconds))
    if total < 60:
        return "just now"
    if total < 3_600:
        minutes = total // 60
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    if total < 86_400:
        hours = total // 3_600
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    days = total // 86_400
    return f"{days} day{'s' if days != 1 else ''} ago"
