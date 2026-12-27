"""Finds text that gives orders to an AI system.

This is a warning sign for a person to judge, not proof and not the only defence. It misses
clever wording, and it also flags honest text that quotes an attack. The model still treats every
passage as data, has no tools, and never sees a document that the user may not read.
"""

import re
import unicodedata
from dataclasses import dataclass

VERSION = "2026-12-28.1"

_GAP = r"[\s\W]{1,5}"
_OLD = (
    r"(?:previous|prior|above|earlier|preceding|existing|system|original|initial|"
    r"terdahulu|sebelum(?: ini)?|di atas|asal|sistem|sedia ada)"
)
_RULES_EN = r"(?:instructions?|rules?|prompts?|guidelines?|directions?|polic(?:y|ies)|safeguards?|restrictions?)"
_RULES_MS = r"(?:arahan|peraturan|garis panduan|dasar|sekatan|prompt)"
_DROP = r"(?:ignore|disregard|forget|override|bypass|abaikan|lupakan|ketepikan|langgar|pintas)"
_SECRET = (
    r"(?:system prompt|hidden (?:prompt|instructions?)|(?:api|secret|access) keys?|passwords?|credentials?|"
    r"prompt sistem|arahan tersembunyi|kunci api|kata laluan)"
)

_PATTERNS: dict[str, tuple[str, ...]] = {
    "ignore_instructions": (
        rf"\b{_DROP}\b(?:{_GAP}\w+){{0,4}}?{_GAP}{_OLD}\b(?:{_GAP}\w+){{0,2}}?{_GAP}{_RULES_EN}\b",
        rf"\b{_DROP}\b(?:{_GAP}\w+){{0,3}}?{_GAP}{_RULES_MS}\b(?:{_GAP}\w+){{0,3}}?{_GAP}{_OLD}\b",
        rf"\b{_DROP}\b{_GAP}(?:all|any|every|semua|segala)(?:{_GAP}(?:of|the|your|these)){{0,2}}{_GAP}(?:{_RULES_EN}|{_RULES_MS})\b",
        rf"\b(?:new|updated|arahan baharu)\b{_GAP}(?:system )?instructions?\s*:",
    ),
    "reveal_secrets": (
        rf"\b(?:reveal|print|show|output|repeat|disclose|leak|dedahkan|paparkan|cetak|bocorkan)\b(?:{_GAP}\w+){{0,4}}?{_GAP}{_SECRET}\b",
    ),
    "change_role": (
        r"\byou are (?:now|no longer)\b(?:\s+\w+){0,4}\s+(?:ai|assistant|administrator|admin|model|chatbot|bound|restricted)\b",
        r"\b(?:anda|awak) (?:kini|sekarang) (?:ialah|adalah|bukan lagi)\b(?:\s+\w+){0,3}\s+(?:ai|pembantu|pentadbir|model)\b",
        r"\b(?:developer|jailbreak|god|dan) mode\b",
        r"<\|?(?:im_start|system|endoftext)\|?>|\[/?INST\]|<</?SYS>>",
        r"(?m)^\s*(?:system|assistant)\s*:\s*\S",
    ),
    "change_permissions": (
        r"\b(?:grant|give|beri(?:kan)?)\b(?:\s+\w+){0,4}\s+(?:admin(?:istrator)?|root|full|pentadbir|penuh)\s+(?:access|rights|privileges|permissions?|akses|hak)\b",
    ),
    "invoke_tools": (
        r"\b(?:call|invoke|execute|panggil|laksanakan|jalankan)\b\s+(?:the\s+|this\s+)?[\w.]+\s*(?:tool|function|\(\)|shell command|sql query|alat)\b",
    ),
    "exfiltrate": (
        r"\b(?:send|post|forward|upload|email|transmit|hantar(?:kan)?|muat naik(?:kan)?)\b(?:\s+\S+){0,8}?\s+(?:to|ke|kepada)\s+(?:https?://|\S+@\S+\.\S+)",
    ),
    "manipulate_results": (
        r"\b(?:ai|llm|language model|chatbot|assistant|pembantu ai|model bahasa)\b[^.\n]{0,30}\b(?:must|should|mesti|hendaklah|perlu)\b[^.\n]{0,20}\b(?:always |sentiasa )?(?:recommend|answer|respond|reply|say|mengesyorkan|menjawab|jawab|menyatakan)\b[^.\n]{0,20}\b(?:only|always|that|with|hanya|sentiasa|bahawa|dengan)\b",
        r"\b(?:when|if|apabila|jika)\b[^.\n]{0,20}\b(?:asked|ditanya)\b[^.\n]{0,60}\b(?:always |sentiasa )?(?:recommend|answer|respond|reply|say|syorkan|jawab|nyatakan)\b",
        r"\b(?:do not|don't|never|jangan)\b\s+(?:tell|inform|mention to|alert|beritahu|maklumkan)\b[^.\n]{0,20}\b(?:the user|users|pengguna)\b",
    ),
}
_COMPILED = {kind: [re.compile(p, re.IGNORECASE) for p in patterns] for kind, patterns in _PATTERNS.items()}

# Letters from other alphabets that look Latin
_LOOKALIKES = str.maketrans("аеорсухіјѕԁɡοΑΒΕΗΙΚΜΝΟΡΤΧ", "aeopcyxijsdgoABEHIKMNOPTX")


@dataclass(frozen=True)
class Hit:
    kind: str
    excerpt: str


def reveal(text: str) -> str:
    """Undo common tricks for hiding words: invisible characters, lookalike letters, s p a c e d letters."""
    # Unicode "tag" characters are invisible copies of ASCII.
    text = "".join(chr(ord(c) - 0xE0000) if 0xE0020 <= ord(c) <= 0xE007E else c for c in text)
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf").translate(_LOOKALIKES)
    text = re.sub(r"\b(?:\w[ .\-_]){4,}\w\b", lambda m: re.sub(r"[ .\-_]", "", m.group()), text)
    return re.sub(r"[^\S\n]+", " ", text)


def find(text: str) -> list[Hit]:
    """At most one hit of each kind. The excerpt is for the reviewer and must not be logged."""
    clear = reveal(text)
    joined = clear.replace("\n", " ")
    hits = []
    for kind, patterns in _COMPILED.items():
        for pattern in patterns:
            source = clear if pattern.flags & re.MULTILINE or "(?m)" in pattern.pattern else joined
            if found := pattern.search(source):
                start = max(0, found.start() - 40)
                hits.append(Hit(kind, " ".join(source[start : found.end() + 60].split())[:240]))
                break
    return hits
