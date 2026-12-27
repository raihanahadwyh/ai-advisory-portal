"""Decides which products match and in what order. No AI here: the same needs always give the same result.

Each condition is checked against the catalogue and is met, not met or unknown.
Unknown is never counted as met. The checks then decide the class:

- exact: every mandatory condition is met.
- partial: designed for at least one purpose asked for, with a gap elsewhere.
- alternative: made for a nearby purpose, but meets a condition that most of the catalogue does not.
- excluded: anything else. It is never recommended, whatever its score.

Scores only order products inside a class.
"""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.ai.recommender.catalogue import NeedTag, Product

TOP = 3


class Requirement(StrEnum):
    PURPOSE = "purpose"
    SETTING = "setting"
    PAYLOAD = "payload"
    RUNTIME = "runtime"
    LIFT = "lift"
    LANGUAGES = "languages"
    BUDGET = "budget"
    LEAD_TIME = "lead_time"
    UNSUPPORTED = "unsupported"  # asked for, but the catalogue has no such information


class Result(StrEnum):
    MET = "met"
    NOT_MET = "not_met"
    UNKNOWN = "unknown"


class MatchClass(StrEnum):
    EXACT = "exact"
    PARTIAL = "partial"
    ALTERNATIVE = "alternative"
    EXCLUDED = "excluded"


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
    match: MatchClass = MatchClass.EXCLUDED
    score: float = 0
    # Conditions that this product meets and most of the catalogue does not
    distinctive: list[Requirement] = field(default_factory=list)

    @property
    def exact(self) -> bool:
        return self.match == MatchClass.EXACT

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
    """Every related product, classified, best first. Products for unrelated purposes are left out."""
    weights = weights or Weights()
    related = [p for p in products if set(needs.tags) & {*p.primary_tags, *p.related_tags}]
    if not related:
        return []
    dearest = max(p.price_max for p in related)
    slowest = max(p.lead_time_weeks for p in related)
    common = _met_by_most(products, needs)
    matches = []
    for product in related:
        match = Match(product, check(product, needs))
        match.distinctive = [
            c.requirement
            for c in match.mandatory
            if c.met and c.requirement not in {Requirement.PURPOSE, Requirement.BUDGET, Requirement.LEAD_TIME, *common}
        ]
        match.match = classify(match)
        covered = [1 if t in product.primary_tags else 0.4 if t in product.related_tags else 0 for t in needs.tags]
        wishes = [c.met for c in match.criteria if c.preferred]
        match.score = round(
            weights.purpose * (max(covered) if needs.any_purpose else sum(covered) / len(covered))
            + weights.preferences * (sum(wishes) / len(wishes) if wishes else 1)
            + weights.price * (1 - (product.price_min + product.price_max) / 2 / dearest)
            + weights.lead_time * (1 - product.lead_time_weeks / slowest),
            2,
        )
        matches.append(match)
    order = list(MatchClass)
    matches.sort(key=lambda m: (order.index(m.match), m.gaps, -m.score, m.product.id))
    return matches


def classify(match: Match) -> MatchClass:
    if all(c.met for c in match.mandatory):
        return MatchClass.EXACT
    if match.serves_purpose:
        return MatchClass.PARTIAL
    # A low price or indoor use says little about fit, because most products have it.
    return MatchClass.ALTERNATIVE if match.distinctive else MatchClass.EXCLUDED


def recommended(matches: list[Match]) -> list[Match]:
    """At most TOP. The list is never padded with excluded products."""
    return [m for m in matches if m.match != MatchClass.EXCLUDED][:TOP]


def impossible(products: list[Product], needs: Needs) -> list[Criterion]:
    """Mandatory conditions that nothing in the whole catalogue meets, whatever its purpose."""
    checked = [check(p, needs) for p in products]
    return [
        row[0]
        for row in zip(*(_keyed(c) for c in checked), strict=True)
        if row[0].requirement not in (Requirement.PURPOSE, Requirement.UNSUPPORTED)
        and all(c.result == Result.NOT_MET for c in row)
    ]


def check(product: Product, needs: Needs) -> list[Criterion]:
    """One result for each stated or confirmed condition."""
    purposes = [tuple(needs.tags)] if needs.any_purpose else [(tag,) for tag in needs.tags]
    criteria = [
        Criterion(Requirement.PURPOSE, _known(bool(set(tags) & set(product.primary_tags))), tags) for tags in purposes
    ]
    for requirement, result in _conditions(product, needs).items():
        if requirement not in needs.assumed:
            criteria.append(Criterion(requirement, result, preferred=requirement in needs.preferences))
    criteria += [Criterion(Requirement.UNSUPPORTED, Result.UNKNOWN, phrase=p) for p in needs.unsupported]
    return criteria


def _conditions(product: Product, needs: Needs) -> dict[Requirement, Result]:
    results = {}
    if needs.setting:
        # The catalogue says "Cloud/On-premise" for software, so indoor or outdoor is not stated.
        listed = product.setting.lower()
        results[Requirement.SETTING] = Result.UNKNOWN if "cloud" in listed else _known(needs.setting in listed)
    if needs.min_payload_kg:
        results[Requirement.PAYLOAD] = _known(product.payload_kg >= needs.min_payload_kg)
    if needs.min_runtime_hours:
        results[Requirement.RUNTIME] = _known(product.runtime_hours >= needs.min_runtime_hours)
    if needs.lift_required:
        results[Requirement.LIFT] = _known(product.lift)
    if needs.languages:
        results[Requirement.LANGUAGES] = _known(set(needs.languages) <= set(product.languages))
    if needs.max_budget_rm:
        if product.price_min <= needs.max_budget_rm < product.price_max:
            results[Requirement.BUDGET] = Result.UNKNOWN  # depends on the quotation
        else:
            results[Requirement.BUDGET] = _known(product.price_max <= needs.max_budget_rm)
    if needs.max_lead_time_weeks:
        results[Requirement.LEAD_TIME] = _known(product.lead_time_weeks <= needs.max_lead_time_weeks)
    return results


def _known(passed: bool) -> Result:
    return Result.MET if passed else Result.NOT_MET


def _keyed(criteria: list[Criterion]) -> list[Criterion]:
    return sorted(criteria, key=lambda c: (c.requirement, c.tags, c.phrase))


def _met_by_most(products: list[Product], needs: Needs) -> set[Requirement]:
    results = [_conditions(p, needs) for p in products]
    return {r for r in Requirement if sum(x.get(r) == Result.MET for x in results) * 2 > len(products)}
