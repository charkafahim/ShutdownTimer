"""Duration parsing, validation and formatting. No GUI dependencies."""

from __future__ import annotations

import math
import re
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum

MAX_SECONDS = 24 * 60 * 60
_MAX_INPUT_LENGTH = 12
_NUMBER = re.compile(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")


class Unit(Enum):
    SECONDS = ("Seconds", 1)
    MINUTES = ("Minutes", 60)
    HOURS = ("Hours", 3600)

    def __init__(self, label: str, factor: int) -> None:
        self.label = label
        self.factor = factor


class DurationError(ValueError):
    """The typed duration cannot be used. The message is shown to the user."""


def parse_duration(text: str, unit: Unit) -> int:
    """Convert the user's text into a whole number of seconds (1..MAX_SECONDS).

    Commas are rejected on purpose: "1,800" must never be read as 1.8.
    """
    value = text.strip()
    if not value:
        raise DurationError("Enter a duration.")
    if value.startswith("-"):
        raise DurationError("Duration must be greater than zero.")
    if "," in value:
        raise DurationError("Don't use commas. Type 1800 or 1.5.")
    if len(value) > _MAX_INPUT_LENGTH:
        raise DurationError("The maximum duration is 24 hours.")
    if not _NUMBER.fullmatch(value):
        raise DurationError("Use digits only, for example 30 or 1.5.")

    number = Decimal(value)
    if unit is Unit.SECONDS and number != number.to_integral_value():
        raise DurationError("Seconds must be a whole number.")

    seconds = int((number * unit.factor).to_integral_value(ROUND_HALF_UP))
    if seconds < 1:
        raise DurationError("Duration must be at least 1 second.")
    if seconds > MAX_SECONDS:
        raise DurationError("The maximum duration is 24 hours.")
    return seconds


def whole_seconds(remaining: float) -> int:
    """Round remaining time up, ignoring floating point noise."""
    return max(0, math.ceil(remaining - 1e-6))


def format_hms(seconds: int) -> str:
    hours, rest = divmod(max(0, seconds), 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def describe(seconds: int) -> str:
    """Human readable length, e.g. '1 hour 30 minutes'."""
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    parts = [
        f"{amount} {name}{'' if amount == 1 else 's'}"
        for amount, name in ((hours, "hour"), (minutes, "minute"), (secs, "second"))
        if amount
    ]
    return " ".join(parts) or "0 seconds"
