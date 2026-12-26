"""Tells Bahasa Melayu from English by counting common words. No model call needed."""

import re
from typing import Literal

Language = Literal["ms", "en"]

_COMMON = {
    "ms": "yang dan untuk dengan dalam apakah apa adalah pada ini itu di ke dari daripada oleh kepada bagi "
    "bagaimana berapa siapa bila mengapa kenapa boleh tidak akan telah atau sebagai saya kami perlu semua "
    "dokumen mesin robot kerajaan awam sektor nyatakan terangkan senaraikan jelaskan ialah antara mana ada "
    "berikan sasaran",
    "en": "the and of for with in what is are on this that to from by how many who when why can not will has have or "
    "as i we should all a an does do which list explain describe government public their it be was were",
}
_WORDS = {language: frozenset(words.split()) for language, words in _COMMON.items()}


def detect_language(text: str) -> Language | None:
    """None when the evidence is balanced, for example a single name or an even mix."""
    words = re.findall(r"[a-z]+", text.lower())
    # "berapakah", "adakah": the question suffix -kah marks Malay.
    words = [w.removesuffix("kah") if w.removesuffix("kah") in _WORDS["ms"] else w for w in words]
    malay, english = (sum(word in _WORDS[language] for word in words) for language in ("ms", "en"))
    if malay == english:
        return None
    return "ms" if malay > english else "en"
