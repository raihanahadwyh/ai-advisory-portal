"""Decides which three products to show and in what order. No AI here: the same needs always give the same result.

Each condition is checked against the catalogue and is met, not met or unknown. Unknown is never counted as met.
Every product is ranked, so there are always three. The label says how good each one really is:

- best: the first product, if it is made for the purpose.
- alternative: also made for the purpose, but ranked lower.
- related: not made for the purpose. It is only among the closest, and is never called a match.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.ai.recommender.catalogue import NeedTag, Product
from app.ai.recommender.description import describes

TOP = 3
SOFTWARE = "Software"  # the catalogue's category. It has no load, battery or lift use

# Where to look next for the purposes that have fewer than two related products in product_tags.json.
NEARBY = {
    NeedTag.EQUIPMENT_INSPECTION: {NeedTag.OUTDOOR_PATROL},  # it also has a thermal camera
    NeedTag.REMOTE_CONSULTATION: {NeedTag.SELF_SERVICE_INFORMATION},
    NeedTag.DOCUMENT_DIGITISATION: {NeedTag.QUEUE_MANAGEMENT, NeedTag.SELF_SERVICE_INFORMATION},
    NeedTag.EDUCATION: {NeedTag.SELF_SERVICE_INFORMATION, NeedTag.VIRTUAL_ASSISTANT},
}


class Requirement(StrEnum):
    PURPOSE = "purpose"
    SETTING = "setting"
    PAYLOAD = "payload"
    RUNTIME = "runtime"
    LIFT = "lift"
    LANGUAGES = "languages"
    BUDGET = "budget"
    LEAD_TIME = "lead_time"
    UNSUPPORTED = "unsupported"  # has no column of its own, so it is looked up in the product description


class Result(StrEnum):
    MET = "met"
    NOT_MET = "not_met"
    UNKNOWN = "unknown"


class MatchClass(StrEnum):
    BEST = "best"
    ALTERNATIVE = "alternative"
    RELATED = "related"


class Conditions(BaseModel):
    """What the user asked for. None or empty means not stated, and is never assumed."""

    tags: list[NeedTag] = []
    any_purpose: bool = False  # the tags are readings of one broad need, so one is enough
    setting: Literal["indoor", "outdoor"] | None = None
    min_payload_kg: float | None = None
    min_runtime_hours: float | None = None
    lift_required: bool | None = None
    languages: list[Literal["BM", "EN", "ZH", "TA"]] = []
    max_budget_rm: float | None = None
    max_lead_time_weeks: float | None = None
    preferences: list[Requirement] = []  # wishes, not conditions
    unsupported: list[str] = Field(default=[], max_length=8)

    @field_validator("min_payload_kg", "min_runtime_hours", "max_budget_rm", "max_lead_time_weeks")
    @classmethod
    def zero_means_not_stated(cls, value: float | None) -> float | None:
        return value if value and value > 0 else None


class Needs(Conditions):
    """Conditions plus what was only inferred. An assumption is shown, but not checked until the user confirms it."""

    assumed: list[Requirement] = []
    # not_covered: the catalogue has nothing for it, and the tags are only the nearest purposes.
    # unclear: still not known after one question.
    purpose: Literal["known", "not_covered", "unclear"] = "known"


@dataclass(frozen=True)
class Weights:
    """Judgements, not facts. tests/test_recommender.py checks how much they matter."""

    purpose: float = 50
    preferences: float = 25
    price: float = 15
    lead_time: float = 10


@dataclass(frozen=True)
class Criterion:
    """One condition checked against one product."""

    requirement: Requirement
    result: Result
    tags: tuple[NeedTag, ...] = ()  # for a purpose
    phrase: str = ""  # for an unsupported condition
    preferred: bool = False

    @property
    def met(self) -> bool:
        return self.result == Result.MET


@dataclass
class Match:
    product: Product
    criteria: list[Criterion]
    distance: int  # from the purpose: 0 is made for it, 3 is unrelated
    score: float = 0
    match: MatchClass = MatchClass.RELATED

    @property
    def mandatory(self) -> list[Criterion]:
        return [c for c in self.criteria if not c.preferred]

    @property
    def serves_purpose(self) -> bool:
        return any(c.met for c in self.criteria if c.requirement == Requirement.PURPOSE)

    @property
    def gaps(self) -> float:
        """Not known counts as half: it may still turn out to fit."""
        return sum({Result.MET: 0, Result.UNKNOWN: 0.5, Result.NOT_MET: 1}[c.result] for c in self.mandatory)


def rank(products: list[Product], needs: Needs, weights: Weights | None = None) -> list[Match]:
    """Every product, best first. The first three are shown.

    Order: made for the purpose, how near its purpose is, fewest gaps, then the score.
    """
    weights = weights or Weights()
    dearest = max((p.price_max or 0 for p in products), default=0) or 1
    slowest = max((p.lead_time_weeks or 0 for p in products), default=0) or 1
    matches = []
    for product in products:
        match = Match(product, check(product, needs), distance(product, needs.tags))
        covered = [1 if t in product.primary_tags else 0.4 if t in product.related_tags else 0 for t in needs.tags]
        covered = covered or [0]
        wishes = [c.met for c in match.criteria if c.preferred]
        match.score = round(
            weights.purpose * (max(covered) if needs.any_purpose else sum(covered) / len(covered))
            + weights.preferences * (sum(wishes) / len(wishes) if wishes else 1)
            # An unknown price or delivery time earns nothing.
            + (
                0
                if product.price_max is None
                else weights.price * (1 - (product.price_min + product.price_max) / 2 / dearest)
            )
            + (0 if product.lead_time_weeks is None else weights.lead_time * (1 - product.lead_time_weeks / slowest)),
            2,
        )
        matches.append(match)
    # An assumption is not counted as a gap, but a product that already fits it goes first.
    doubts = {p.id: sum(_conditions(p, needs).get(r) == Result.NOT_MET for r in needs.assumed) for p in products}
    matches.sort(key=lambda m: (not m.serves_purpose, m.distance, m.gaps, doubts[m.product.id], -m.score, m.product.id))
    for position, match in enumerate(matches):
        if match.serves_purpose:
            match.match = MatchClass.ALTERNATIVE if position else MatchClass.BEST
    return matches


def distance(product: Product, tags: list[NeedTag]) -> int:
    asked, near = set(tags), {n for t in tags for n in NEARBY.get(t, ())}
    made_for = set(product.primary_tags)
    return 0 if asked & made_for else 1 if asked & set(product.related_tags) else 2 if near & made_for else 3


def check(product: Product, needs: Needs) -> list[Criterion]:
    """One result for each stated or confirmed condition."""
    if needs.purpose != "known":
        fits = Result.NOT_MET if needs.purpose == "not_covered" else Result.UNKNOWN
        criteria = [Criterion(Requirement.PURPOSE, fits)]
    else:
        purposes = [tuple(needs.tags)] if needs.any_purpose else [(tag,) for tag in needs.tags]
        criteria = [
            Criterion(Requirement.PURPOSE, _known(bool(set(tags) & set(product.primary_tags))), tags)
            for tags in purposes
        ]
    for requirement, result in _conditions(product, needs).items():
        if requirement not in needs.assumed:
            criteria.append(Criterion(requirement, result, preferred=requirement in needs.preferences))
    for phrase in needs.unsupported:
        # A description that is silent does not mean that the product lacks it.
        found = Result.MET if describes(product.use_case, phrase) else Result.UNKNOWN
        criteria.append(Criterion(Requirement.UNSUPPORTED, found, phrase=phrase))
    return criteria


def _conditions(product: Product, needs: Needs) -> dict[Requirement, Result]:
    results = {}
    if needs.setting:
        # The catalogue says "Cloud/On-premise" for software, so indoor or outdoor is not stated.
        listed = product.setting.lower()
        results[Requirement.SETTING] = Result.UNKNOWN if "cloud" in listed else _known(needs.setting in listed)
    if needs.min_payload_kg:
        results[Requirement.PAYLOAD] = _known(_at_least(product.payload_kg, needs.min_payload_kg))
    if needs.min_runtime_hours:
        results[Requirement.RUNTIME] = _known(_at_least(product.runtime_hours, needs.min_runtime_hours))
    if needs.lift_required:
        results[Requirement.LIFT] = _known(product.lift)
    if needs.languages:
        spoken = product.languages
        results[Requirement.LANGUAGES] = _known(None if spoken is None else set(needs.languages) <= set(spoken))
    if needs.max_budget_rm:
        if product.price_max is None:
            results[Requirement.BUDGET] = Result.UNKNOWN
        elif product.price_min <= needs.max_budget_rm < product.price_max:
            results[Requirement.BUDGET] = Result.UNKNOWN  # depends on the quotation
        else:
            results[Requirement.BUDGET] = _known(product.price_max <= needs.max_budget_rm)
    if needs.max_lead_time_weeks:
        results[Requirement.LEAD_TIME] = _known(_at_least(needs.max_lead_time_weeks, product.lead_time_weeks))
    return results


def _at_least(value: float | None, wanted: float | None) -> bool | None:
    return None if value is None or wanted is None else value >= wanted


def _known(passed: bool | None) -> Result:
    """None means that the catalogue does not say."""
    return Result.UNKNOWN if passed is None else Result.MET if passed else Result.NOT_MET
