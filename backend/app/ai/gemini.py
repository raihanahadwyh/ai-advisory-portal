"""The only module that talks to Gemini. Everything else uses the two protocols below."""

import logging
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol, TypeVar

import httpx
import httpx2
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings

log = logging.getLogger("app.ai")
# Google's library sends requests with httpx2, or with httpx if httpx2 is missing. A timeout looks different in each.
NETWORK_ERRORS = (httpx.HTTPError, httpx2.HTTPError)
Schema = TypeVar("Schema", bound=BaseModel)


class AiError(Exception):
    """The provider could not do the work. The message is for administrators; users see a wording of `code`."""

    def __init__(self, message: str, code: str = "ai_unavailable"):
        super().__init__(message)
        self.code = code


class InvalidOutput(AiError):
    """The model replied, but not in the required format."""


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0


class Llm(Protocol):
    name: str

    def generate(self, instructions: str, content: str, schema: type[Schema]) -> tuple[Schema, Usage]: ...


class Embedder(Protocol):
    name: str

    def embed_documents(self, title: str, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_question(self, text: str) -> list[float]: ...


@dataclass(frozen=True)
class Problem:
    text: str  # for administrators
    temporary: bool

    @property
    def code(self) -> str:
        return "ai_daily_limit" if "daily limit" in self.text else "ai_unavailable"


OUT_OF_TIME = Problem("The AI service did not answer in time.", True)


def _examine(exc: errors.APIError | httpx.HTTPError | httpx2.HTTPError) -> Problem:
    if isinstance(exc, NETWORK_ERRORS):
        return Problem("The AI service could not be reached.", True)
    # The details name the limit that was reached. They hold no key or user text.
    limits = _quota_ids(exc)
    log.warning("AI service error %s %s", exc.code, " ".join(limits), extra={"code": exc.code, "limits": limits})
    return Problem(*_describe(exc))


def with_retries[Result](
    call: Callable[[], Result], waits: Sequence[float], sleep: Callable[[float], None] = time.sleep
) -> Result:
    """Retry rate limits, provider faults and network faults. Anything else fails at once."""
    for attempt in range(len(waits) + 1):
        try:
            return call()
        except (errors.APIError, *NETWORK_ERRORS) as exc:
            problem = _examine(exc)
        if not problem.temporary or attempt == len(waits):
            log.error("AI call failed", extra={"problem": problem.text, "attempts": attempt + 1})
            raise AiError(problem.text, problem.code)
        log.warning("AI call will be retried", extra={"problem": problem.text, "wait_seconds": waits[attempt]})
        sleep(waits[attempt])
    raise AssertionError("unreachable")


def _quota_ids(exc: errors.APIError) -> list[str]:
    return sorted(set(re.findall(r"'quotaId': '(\w+)", str(exc.details))))


def _describe(exc: errors.APIError) -> tuple[str, bool]:
    if exc.code == 429:
        if any("PerDay" in quota for quota in _quota_ids(exc)):
            return "The AI service's daily limit has been reached. It resets at midnight Pacific time.", False
        return "The AI service's usage limit has been reached.", True
    if exc.code in (401, 403) or "api key" in str(exc.message).lower():
        return "The AI service rejected the API key.", False
    if exc.code == 404:
        return "The configured AI model does not exist.", False
    return "The AI service reported an error.", exc.code >= 500


CALL_SECONDS = 20  # one model call normally takes 1 to 5
SHORTEST_CALL = 10  # the provider refuses a shorter time limit
REST_SECONDS = 60
_resting: dict[str, float] = {}  # models that were just overloaded, and until when they are tried last


class GeminiLlm:
    """The main model, then the backup, inside one time limit. One object serves one request."""

    def __init__(
        self, client: genai.Client, models: Sequence[str], seconds: float,
        clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep,
    ):  # fmt: skip
        self.client, self.models, self.clock, self.sleep = client, [m for m in models if m], clock, sleep
        self.ends = clock() + seconds
        self.used: list[str] = []
        self.given_up: set[str] = set()

    @property
    def name(self) -> str:
        """The models that answered, for the log."""
        return ", ".join(self.used) or self.models[0]

    def generate(self, instructions: str, content: str, schema: type[Schema]) -> tuple[Schema, Usage]:
        response = self._ask_in_turn(instructions, content, schema)
        counts = response.usage_metadata
        usage = Usage(
            (counts and counts.prompt_token_count) or 0,
            ((counts and counts.candidates_token_count) or 0) + ((counts and counts.thoughts_token_count) or 0),
        )
        try:
            return schema.model_validate_json(response.text or ""), usage
        except ValidationError as exc:
            raise InvalidOutput("The AI service gave an unreadable reply.") from exc

    def _ask_in_turn(self, instructions: str, content: str, schema: type[Schema]) -> types.GenerateContentResponse:
        """Two rounds. A model that was just overloaded goes last, so the next question does not wait for it again."""
        order = sorted(self.models, key=lambda m: _resting.get(m, 0) > self.clock())
        problems: list[Problem] = []
        for wait, model in [*((0, m) for m in order), *((2, m) for m in order)]:
            left = self.ends - self.clock() - wait
            if model in self.given_up or left < SHORTEST_CALL:
                continue
            self.sleep(wait)
            config = types.GenerateContentConfig(
                system_instruction=instructions,
                response_mime_type="application/json",
                response_json_schema=schema.model_json_schema(),
                http_options=types.HttpOptions(timeout=round(min(left, CALL_SECONDS) * 1000)),
            )
            try:
                response = self.client.models.generate_content(model=model, contents=content, config=config)
            except (errors.APIError, *NETWORK_ERRORS) as exc:
                problem = _examine(exc)
                problems.append(problem)
                log.warning("AI model failed", extra={"model": model, "problem": problem.text})
                if problem.temporary:
                    _resting[model] = self.clock() + REST_SECONDS
                else:
                    self.given_up.add(model)
                continue
            if model not in self.used:
                self.used.append(model)
            return response
        # "Try again shortly" is only right if at least one model may be back soon.
        worst = next((p for p in problems if p.temporary), problems[0] if problems else OUT_OF_TIME)
        log.error("AI call failed", extra={"problem": worst.text, "attempts": len(problems)})
        raise AiError(worst.text, worst.code)


class GeminiEmbedder:
    def __init__(self, client: genai.Client, model: str, dimensions: int):
        self.client, self.name, self.dimensions = client, model, dimensions

    def embed_documents(self, title: str, texts: Sequence[str]) -> list[list[float]]:
        # Per-minute limits clear within a minute, so indexing waits longer than a user would.
        return self._embed([f"title: {title} | text: {text}" for text in texts], waits=(10, 30, 60, 60))

    def embed_question(self, text: str) -> list[float]:
        # Somebody is waiting for this one.
        return self._embed([f"task: search result | query: {text}"], waits=(1,), seconds=SHORTEST_CALL)[0]

    def _embed(self, texts: Sequence[str], waits: Sequence[float], seconds: int = 60) -> list[list[float]]:
        # gemini-embedding-2 takes its task from these prefixes. Each text needs its own
        # Content object; a plain list would be merged into one embedding.
        contents = [types.Content(parts=[types.Part(text=text)]) for text in texts]
        config = types.EmbedContentConfig(
            output_dimensionality=self.dimensions, http_options=types.HttpOptions(timeout=seconds * 1000)
        )
        response = with_retries(
            lambda: self.client.models.embed_content(model=self.name, contents=contents, config=config), waits
        )
        vectors = [e.values or [] for e in response.embeddings or []]
        if len(vectors) != len(texts) or any(len(v) != self.dimensions for v in vectors):
            raise AiError("The AI service returned unexpected embeddings. Check EMBEDDING_MODEL.")
        return vectors


@lru_cache
def _client() -> genai.Client:
    key = get_settings().gemini_api_key
    if key is None:
        raise AiError("AI features are not configured. Set GEMINI_API_KEY in .env.", "ai_not_configured")
    return genai.Client(api_key=key.get_secret_value(), http_options=types.HttpOptions(timeout=60_000))


def get_llm() -> Llm:
    settings = get_settings()
    return GeminiLlm(_client(), (settings.llm_model, settings.llm_backup_model), settings.ai_total_seconds)


def get_embedder() -> Embedder:
    settings = get_settings()
    return GeminiEmbedder(_client(), settings.embedding_model, settings.embedding_dimensions)
