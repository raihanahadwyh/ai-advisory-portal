"""Cuts page text into searchable pieces. A piece never crosses a page, so its page is certain."""

import re
from collections import Counter

MAX_CHARACTERS = 1200
OVERLAP = 150
MIN_CHARACTERS = 40  # shorter pieces are stray labels
_EDGE_LINES = 3
_LONGEST_HEADER = 100  # a longer repeated line is content, such as a standard paragraph


def _pattern(line: str) -> str:
    return re.sub(r"\d+", "#", line).strip().lower()


def repeated_edge_lines(pages: list[str]) -> set[str]:
    """Headers and footers: outer lines that recur, ignoring digits, on many pages."""
    counts: Counter[str] = Counter()
    for text in pages:
        lines = [line for line in text.split("\n") if line]
        edges = lines[:_EDGE_LINES] + lines[-_EDGE_LINES:]
        counts.update({_pattern(line) for line in edges if len(line) <= _LONGEST_HEADER})
    return {pattern for pattern, count in counts.items() if count >= max(4, len(pages) * 0.1)}


def remove_edge_lines(text: str, repeated: set[str]) -> str:
    lines = [line for line in text.split("\n") if line]
    last = len(lines) - _EDGE_LINES
    return "\n".join(
        line for i, line in enumerate(lines) if not ((i < _EDGE_LINES or i >= last) and _pattern(line) in repeated)
    )


def split_page(text: str) -> list[str]:
    pieces, start = [], 0
    while start < len(text):
        end = len(text) if len(text) - start <= MAX_CHARACTERS else _best_break(text, start)
        pieces.append(text[start:end].strip())
        if end == len(text):
            break
        # Step back for the overlap, then forward to the start of a word.
        restart = max(end - OVERLAP, start + 1)
        start = next((i + 1 for i in range(restart, end) if text[i].isspace()), end)
    return [piece for piece in pieces if len(piece) >= MIN_CHARACTERS]


def _best_break(text: str, start: int) -> int:
    """Prefer the last sentence end, then line end, then space, in the second half of the window."""
    window = text[start : start + MAX_CHARACTERS]
    for pattern in (r"[.!?]\s", r"\n", r"\s"):
        ends = [m.end() for m in re.finditer(pattern, window) if m.end() > MAX_CHARACTERS // 2]
        if ends:
            return start + ends[-1]
    return start + MAX_CHARACTERS
