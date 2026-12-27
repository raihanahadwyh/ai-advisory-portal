"""Finds the words in a passage that a statement relies on, so they can be checked and highlighted."""

import re

MIN_OVERLAP = 0.8  # share of the quote's words that a sentence must contain when the quote is not exact


def locate(quote: str, passage: str) -> tuple[int, int] | None:
    """Where the quote is, ignoring case, spacing and punctuation. PDF text breaks lines in odd places."""
    letters = [(c.casefold()[0], i) for i, c in enumerate(passage) if c.isalnum()]
    wanted = "".join(c.casefold()[0] for c in quote if c.isalnum())
    if len(wanted) < 8:
        return None
    start = "".join(c for c, _ in letters).find(wanted)
    if start >= 0:
        return letters[start][1], letters[start + len(wanted) - 1][1] + 1
    return _closest_sentence(quote, passage)


def _closest_sentence(quote: str, passage: str) -> tuple[int, int] | None:
    words = set(re.findall(r"\w+", quote.casefold()))
    if len(words) < 4:
        return None
    best, span = 0.0, None
    for sentence in re.finditer(r"[^.;•]+(?:[.;]|$|(?=•))", passage):
        share = len(words & set(re.findall(r"\w+", sentence.group().casefold()))) / len(words)
        if share > best:
            blank = len(sentence.group()) - len(sentence.group().lstrip())
            best, span = share, (sentence.start() + blank, sentence.end())
    return span if best >= MIN_OVERLAP else None
