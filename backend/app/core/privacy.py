"""Masks personal identifiers before text is logged or sent to the AI provider."""

import re

_PATTERNS = (
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[email]"),
    (re.compile(r"(?<!\d)\d{6}[- ]?\d{2}[- ]?\d{4}(?!\d)"), "[ic-number]"),  # MyKad
    (re.compile(r"(?<!\d)(?:\+?60[- ]?|0)1\d[- ]?\d{3,4}[- ]?\d{4}(?!\d)"), "[phone]"),
    (re.compile(r"(?<!\d)(?:\+?60[- ]?|0)[3-9]\d?[- ]?\d{3,4}[- ]?\d{4}(?!\d)"), "[phone]"),  # landline
)


def mask_identifiers(text: str) -> str:
    for pattern, label in _PATTERNS:
        text = pattern.sub(label, text)
    return text
