"""Decides which products match and in what order. No AI here: the same needs always give the same result.

A product is an EXACT match when it is designed for every purpose asked for and meets
every mandatory requirement. Any other related product is PARTIAL, with each unmet
requirement named. Scores only order products inside a group, so a low price can
never make up for a failed requirement.
"""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, field_validator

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


class Needs(BaseModel):
    """What the user asked for. None or empty means not stated, and is never assumed."""

    tags: list[NeedTag] = []
    setting: Literal["indoor", "outdoor"] | None = None
    min_payload_kg: float | None = None
    min_runtime_hours: float | None = None
    lift_required: bool | None = None
    languages: list[Literal["BM", "EN", "ZH", "TA"]] = []
    max_budget_rm: float | None = None
    max_lead_time_weeks: float | None = None
    preferences: list[Requirement] = []  # requirements above that are wishes, not conditions

    @field_validator("min_payload_kg", "min_runtime_hours", "max_budget_rm", "max_lead_time_weeks")
    @classmethod
    def zero_means_not_stated(cls, value: float | None) -> float | None:
        return value if value and value > 0 else None


@dataclass(frozen=True)
class Weights:
    """Judgements, not facts. tests/test_recommender.py checks how much they matter."""

    purpose: float = 50
    preferences: float = 25
    price: float = 15
    lead_time: float = 10


@dataclass
class Match:
    product: Product
    exact: bool
    met: list[Requirement] = field(default_factory=list)
    unmet: list[Requirement] = field(default_factory=list)
    unmet_preferences: list[Requirement] = field(default_factory=list)
    budget_uncertain: bool = False  # only the lower end of the price range is within budget
    score: float = 0

    @property
    def failures(self) -> float:
        """A price that may still fit counts as half a failure."""
        return len(self.unmet) - (0.5 if self.budget_uncertain and Requirement.BUDGET in self.unmet else 0)


def rank(products: list[Product], needs: Needs, weights: Weights | None = None) -> list[Match]:
    """The best matches, exact ones first, at most TOP. Unrelated products are never listed."""
    weights = weights or Weights()
    related = [p for p in products if set(needs.tags) & {*p.primary_tags, *p.related_tags}]
    if not related:
        return []
    dearest = max(p.price_max for p in related)
    slowest = max(p.lead_time_weeks for p in related)
    matches = []
    for product in related:
        match = _check(product, needs)
        covered = sum(1 if t in product.primary_tags else 0.4 if t in product.related_tags else 0 for t in needs.tags)
        wishes = [r for r in needs.preferences if r in match.met or r in match.unmet_preferences]
        granted = 1 - len(match.unmet_preferences) / len(wishes) if wishes else 1
        match.score = round(
            weights.purpose * covered / len(needs.tags)
            + weights.preferences * granted
            + weights.price * (1 - (product.price_min + product.price_max) / 2 / dearest)
            + weights.lead_time * (1 - product.lead_time_weeks / slowest),
            2,
        )
        matches.append(match)
    # Exact first; then products designed for the purpose; then fewest failures; then score.
    matches.sort(key=lambda m: (not m.exact, Requirement.PURPOSE in m.unmet, m.failures, -m.score, m.product.id))
    return matches[:TOP]


def _check(product: Product, needs: Needs) -> Match:
    match = Match(product, exact=False)
    for requirement, passed in _results(product, needs, match).items():
        if passed:
            match.met.append(requirement)
        elif requirement in needs.preferences and requirement != Requirement.PURPOSE:
            match.unmet_preferences.append(requirement)
        else:
            match.unmet.append(requirement)
    match.exact = not match.unmet
    return match


def _results(product: Product, needs: Needs, match: Match) -> dict[Requirement, bool]:
    results = {Requirement.PURPOSE: set(needs.tags) <= set(product.primary_tags)}
    if needs.setting:
        # Cloud or on-premise software can be used anywhere.
        results[Requirement.SETTING] = needs.setting in product.setting.lower() or "cloud" in product.setting.lower()
    if needs.min_payload_kg:
        results[Requirement.PAYLOAD] = product.payload_kg >= needs.min_payload_kg
    if needs.min_runtime_hours:
        results[Requirement.RUNTIME] = product.runtime_hours >= needs.min_runtime_hours
    if needs.lift_required:
        results[Requirement.LIFT] = product.lift
    if needs.languages:
        results[Requirement.LANGUAGES] = set(needs.languages) <= set(product.languages)
    if needs.max_budget_rm:
        results[Requirement.BUDGET] = product.price_max <= needs.max_budget_rm
        match.budget_uncertain = product.price_min <= needs.max_budget_rm < product.price_max
    if needs.max_lead_time_weeks:
        results[Requirement.LEAD_TIME] = product.lead_time_weeks <= needs.max_lead_time_weeks
    return results
