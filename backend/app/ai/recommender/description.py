"""Checks a condition against a product's "Use case" text, for things the catalogue has no column for.

"SMS alerts" is met by "Digital queue and appointment management with SMS alerts". Every meaningful word of the
condition must be in the description. One missing word, such as a number or "without", means that it is not known.
"""

import re

# The catalogue is in English, so Malay words and other word forms are mapped to the catalogue's own words.
_SAME = {
    "alert": "notification notify reminder message amaran makluman pemberitahuan notifikasi peringatan mesej",
    "analytics": "analytic analysis analitik analisis",
    "animated": "animation animasi beranimasi",
    "anomaly": "anomalies anomali keganjilan",
    "camera": "kamera",
    "coding": "pengekodan",
    "consultation": "konsultasi",
    "counting": "count mengira pengiraan kira",
    "disinfection": "disinfect disinfecting nyahjangkit",
    "document": "dokumen",
    "drawer": "laci",
    "floor": "tingkat aras lantai",
    "food": "makanan",
    "gauge": "tolok",
    "government": "kerajaan",
    "inspection": "inspect check checking pemeriksaan memeriksa periksa",
    "locked": "lock lockable locking berkunci",
    "management": "manage managing pengurusan",
    "medicine": "medication ubat",
    "night": "malam",
    "ocr": "digitise digitize digitising digitisation mendigitalkan pendigitalan",
    "overflow": "limpahan",
    "patrol": "patrolling rondaan meronda",
    "queue": "queuing giliran",
    "reading": "read bacaan membaca",
    "record": "rekod",
    "room": "bilik",
    "safety": "keselamatan",
    "scanned": "scan scanning imbas diimbas imbasan",
    "search": "searching searchable carian mencari cari",
    "specimen": "sample spesimen",
    "supply": "supplies bekalan",
    "thermal": "terma termal haba temperature suhu",
    "tray": "dulang",
    "ward": "wad",
}
_CANONICAL = {word: name for name, words in _SAME.items() for word in words.split()}
_PHRASES = {
    r"(?:mengira|pengiraan|kira) orang ramai": "crowd counting",
    r"janji temu": "appointment",
    r"pusat panggilan": "call centre",
    r"layan diri": "self service",
}
# Words that say nothing about the feature itself. "No", "not" and "without" are deliberately not here.
_FILLER = set(
    "a an and any are as at be by can could for from function feature has have having include includes including in is "
    "it its must need needs of on or our provide provides send sending sends should support supports system that the "
    "their to answer do handle operate operating operation receive run take work working "
    "use uses using via we when which will with citizen customer people public staff user visitor "
    "ada atau awam beroperasi boleh ciri dan dengan di fungsi hantar kami kepada melalui mempunyai menerima "
    "mengendalikan menghantar mesti orang pelanggan pelawat penduduk pengguna perlu ramai sistem untuk yang".split()
)


def describes(use_case: str, condition: str) -> bool:
    """Whether the description says that the product has this."""
    wanted = _words(condition) - _FILLER
    return bool(wanted) and wanted <= _words(use_case)


def _words(text: str) -> set[str]:
    text = text.lower()
    for pattern, replacement in _PHRASES.items():
        text = re.sub(pattern, replacement, text)
    return {_CANONICAL.get(w, w) for w in map(_singular, re.findall(r"[a-z0-9]+", text))}


def _singular(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "is", "ics", "ies")) else word
