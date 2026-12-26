"""Shared by both workflows: a record of what happened, for the log."""

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from pydantic import BaseModel

from app.ai.gemini import Llm


@dataclass
class Trace:
    """Holds no document text."""

    stages: list[dict] = field(default_factory=list)
    evidence: list[dict] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


def timed(node: Callable[[dict], dict]) -> Callable[[dict], dict]:
    """Record each node's duration, and whether it finished."""

    def run(state: dict) -> dict:
        stage = {"stage": node.__name__, "ok": False}
        state["trace"].stages.append(stage)
        started = time.perf_counter()
        try:
            result = node(state)
            stage["ok"] = True
            return result
        finally:
            stage["ms"] = round((time.perf_counter() - started) * 1000)

    return run


def call_model[Schema: BaseModel](
    llm: Llm, trace: Trace, instructions: str, content: dict, schema: type[Schema]
) -> Schema:
    """User text and documents travel as JSON data, apart from the instructions."""
    value, usage = llm.generate(instructions, json.dumps(content, ensure_ascii=False), schema)
    trace.input_tokens += usage.input_tokens
    trace.output_tokens += usage.output_tokens
    return value


def figures(text: str) -> set[str]:
    """Numbers in a text, ignoring thousands separators."""
    return {match.replace(",", "") for match in re.findall(r"\d+(?:[.,]\d+)*", text)}
