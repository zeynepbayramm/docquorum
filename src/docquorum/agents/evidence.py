"""Checks, without a model, whether a value is printed in the document.

This is the cheapest protection against invented values: no model call, and the same
answer every time. It cannot tell whether a printed value belongs to the right field
(a previous balance is printed too), which is why the verifier also asks a model.
"""

import re
from datetime import date
from typing import Any

from docquorum.normalize import normalize

_NUMBER = re.compile(r"\d[\d.,]*\d|\d")
_TURKISH_NUMBER = re.compile(r"(\d{1,3}(\.\d{3})+|\d+)(,\d{1,2})?")
_ENGLISH_NUMBER = re.compile(r"(\d{1,3}(,\d{3})+|\d+)(\.\d{1,2})?")
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_NUMERIC_DATE = re.compile(r"\b(\d{1,2})([./-])(\d{1,2})\2(\d{4})\b")
_DAY_MONTH_YEAR = re.compile(r"\b(\d{1,2})\s+([^\W\d]+)\.?,?\s+(\d{4})\b")
_MONTH_DAY_YEAR = re.compile(r"\b([^\W\d]+)\.?\s+(\d{1,2}),?\s+(\d{4})\b")
_MONTH_NAMES = (
    "January February March April May June July August September October November December",
    "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık",
)
_MONTHS = {
    normalize(form): number
    for names in _MONTH_NAMES
    for number, name in enumerate(names.split(), start=1)
    for form in (name, name[:3])
}
# Letters count as misread digits only in a token that also has a real digit.
_SCANNED_NUMBER = re.compile(r"(?<!\w)(?=[OolISB.,/-]*\d)[\dOolISB][\dOolISB.,/-]*(?!\w)")
# "lB May 2027": without a real digit, only the month and year show that this is a day.
_SCANNED_DAY = re.compile(r"\b[OolISB]{2}(?=\s+[^\W\d]{3,}\s+\d{4})")
_SCAN_ERRORS = str.maketrans("OolISB", "001158")
_CURRENCY_MARKS = {"TRY": ("TL", "TRY", "₺"), "EUR": ("€",), "GBP": ("£",), "USD": ("$",)}


class DocumentEvidence:
    """Everything printed in a document, prepared once and queried per value."""

    def __init__(self, text: str) -> None:
        self._text = text
        self._compact = normalize(text)
        repaired = _undo_scan_errors(text)
        self._numbers = _numbers_in(text) | _numbers_in(repaired)
        self._dates = _dates_in(text) | _dates_in(repaired)

    def missing_from(self, other: str) -> list[str]:
        """Numbers and dates that `other` mentions and this document does not contain."""
        dates = _dates_in(other) - self._dates
        # Dates are compared as dates, so their parts must not be reported as numbers.
        rest = other
        for pattern in (_ISO_DATE, _NUMERIC_DATE, _DAY_MONTH_YEAR, _MONTH_DAY_YEAR):
            rest = pattern.sub(" ", rest)
        numbers = {
            token
            for token in _NUMBER.findall(rest)
            if (values := _numbers_in(token)) and not values & self._numbers
        }
        return sorted(dates) + sorted(numbers)

    def contains(self, field: str, value: Any) -> bool:
        if field == "currency":
            marks = (*_CURRENCY_MARKS.get(value, ()), value)
            return any(
                re.search(rf"(?<![A-Za-z]){re.escape(m)}(?![A-Za-z])", self._text) for m in marks
            )
        if isinstance(value, int | float):
            return normalize(value) in self._numbers
        if field.endswith("_date"):
            return value in self._dates
        return normalize(value) in self._compact


def _undo_scan_errors(text: str) -> str:
    """Turn letters back into digits where text recognition mixed them up (2O26, l.25O)."""

    def repair(match: re.Match[str]) -> str:
        return match[0].translate(_SCAN_ERRORS)

    return _SCANNED_DAY.sub(repair, _SCANNED_NUMBER.sub(repair, text))


def _numbers_in(text: str) -> set[float]:
    """Read every number the Turkish and the English way, where its form allows it.

    The patterns are strict on purpose. A lenient reading of "1.250,50" also yields 1.25,
    and the most common extraction mistake would then count as proven.
    """
    found = set()
    for token in _NUMBER.findall(text):
        if _TURKISH_NUMBER.fullmatch(token):
            found.add(round(float(token.replace(".", "").replace(",", ".")), 2))
        if _ENGLISH_NUMBER.fullmatch(token):
            found.add(round(float(token.replace(",", "")), 2))
    return found


def _dates_in(text: str) -> set[str]:
    found: set[str] = set()

    def add(year: str, month: int | None, day: str) -> None:
        try:
            found.add(date(int(year), month or 0, int(day)).isoformat())
        except ValueError:
            pass

    for year, month, day in _ISO_DATE.findall(text):
        add(year, int(month), day)
    for first, separator, second, year in _NUMERIC_DATE.findall(text):
        add(year, int(second), first)
        if separator == "/":  # 3/4/2026 is written both ways round
            add(year, int(first), second)
    for day, name, year in _DAY_MONTH_YEAR.findall(text):
        add(year, _MONTHS.get(normalize(name)), day)
    for name, day, year in _MONTH_DAY_YEAR.findall(text):
        add(year, _MONTHS.get(normalize(name)), day)
    return found
