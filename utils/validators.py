from __future__ import annotations


class ValidationError(ValueError):
    __slots__ = ()


def parse_positive_int(value: str, *, max_value: int) -> int:
    try:
        parsed = int(value.strip())
    except ValueError as exc:
        raise ValidationError(f"'{value}' is not a valid whole number.") from exc
    if parsed < 1 or parsed > max_value:
        raise ValidationError(
            f"Value must be between 1 and {max_value:,}."
        )
    return parsed
