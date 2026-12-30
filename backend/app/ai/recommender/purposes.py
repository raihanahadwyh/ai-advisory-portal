"""What products can be for. The purposes come with the catalogue, so another catalogue can have others."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache

from pydantic import BaseModel, Field

from app.ai.language import Language
from app.core.config import get_settings
from app.csv_import.pipeline import tidy

log = logging.getLogger("app.catalogue")

KEY = r"^[a-z][a-z0-9_]{2,39}$"
QUICK_REPLIES = 5


class Names(BaseModel):
    en: str = Field(min_length=2, max_length=120)
    ms: str = Field(min_length=2, max_length=120)

    def __getitem__(self, language: Language) -> str:
        return self.en if language == "en" else self.ms


class Example(BaseModel):
    en: str = Field(max_length=200)
    ms: str = Field(max_length=200)


class Purpose(Names):
    group: str | None = None  # for the quick replies
    near: list[str] = []  # where to look next, if few products are related to it
    example: Example | None = None  # a request that a user can click


class Reviewed(BaseModel):
    """What one description is for. It belongs to the text, so a changed description needs a new review."""

    use_case: str
    primary: list[str] = Field(min_length=1)  # designed for it
    related: list[str] = []  # near it, but not made for it
    use_case_ms: str | None = None
    category_ms: str | None = None


class Purposes(BaseModel):
    groups: dict[str, Names] = {}
    purposes: dict[str, Purpose]
    products: list[Reviewed] = []

    def find(self, use_case: str) -> Reviewed | None:
        wanted = tidy(use_case).casefold()
        return next((p for p in self.products if tidy(p.use_case).casefold() == wanted), None)

    def also(self, other: "Purposes") -> "Purposes":
        """Both together. Where they differ, this one counts."""
        return Purposes(
            groups=other.groups | self.groups,
            purposes=other.purposes | self.purposes,
            products=[*self.products, *(p for p in other.products if self.find(p.use_case) is None)],
        )

    def only(self, products: list) -> "Purposes":
        """Without the purposes that no product is made for, so that nobody is offered them."""
        served = {tag for p in products for tag in p.primary_tags}
        kept = {
            key: purpose.model_copy(update={"near": [n for n in purpose.near if n in served]})
            for key, purpose in self.purposes.items()
            if key in served
        }
        used = {tidy(p.use_case).casefold() for p in products}
        return Purposes(
            groups={k: g for k, g in self.groups.items() if any(p.group == k for p in kept.values())},
            purposes=kept,
            products=[p for p in self.products if tidy(p.use_case).casefold() in used],
        )

    def near(self, tag: str) -> set[str]:
        return set(self.purposes[tag].near) if tag in self.purposes else set()

    def quick_replies(self) -> dict[str, tuple[Names, tuple[str, ...]]]:
        """Broad answers to the clarifying question: the groups, then purposes without a group."""
        replies = {
            key: (names, tuple(k for k, p in self.purposes.items() if p.group == key))
            for key, names in self.groups.items()
        }
        for key, purpose in self.purposes.items():
            if purpose.group not in self.groups:
                replies[key] = (purpose, (key,))
        return dict(list(replies.items())[:QUICK_REPLIES])


@lru_cache
def supplied() -> Purposes:
    """The reviewed purposes of the supplied catalogue."""
    try:
        return Purposes.model_validate_json(get_settings().product_tags_file.read_bytes())
    except (OSError, ValueError) as exc:
        # Then every product counts as not reviewed. The portal still starts.
        log.error(f"product_tags.json cannot be read ({type(exc).__name__})")
        return Purposes(purposes={})


_in_use: ContextVar[Purposes | None] = ContextVar("purposes", default=None)


def current() -> Purposes:
    """The purposes of the catalogue in use, for this request."""
    return _in_use.get() or supplied()


def use(purposes: Purposes | None) -> None:
    _in_use.set(purposes)


@contextmanager
def using(purposes: Purposes) -> Iterator[None]:
    token = _in_use.set(purposes)
    try:
        yield
    finally:
        _in_use.reset(token)
