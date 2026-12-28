"""Decides when two extracted values mean the same thing.

Voting and scoring share this rule. Otherwise "0500 000 12 34" and "05000001234" would
count as a disagreement in one place and as a match in the other.
"""

from typing import Any

# Turkish has a dotted and a dotless i, and models often confuse them when changing case.
_LETTER_I = str.maketrans({"İ": "i", "I": "i", "ı": "i"})


def normalize(value: Any) -> Any:
    if isinstance(value, str):
        return "".join(value.translate(_LETTER_I).casefold().split()).strip(".,;:")
    if isinstance(value, int | float) and not isinstance(value, bool):
        return round(float(value), 2)
    return value


def same_value(left: Any, right: Any) -> bool:
    return normalize(left) == normalize(right)
