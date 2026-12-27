"""The only module that talks to Gemini. Everything else uses the two protocols below."""

import logging
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol, TypeVar

import httpx
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings

log = logging.getLogger("app.ai")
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


def with_retries[Result](
    call: Callable[[], Result], waits: Sequence[float], sleep: Callable[[float], None] = time.sleep
) -> Result:
    """Retry rate limits, provider faults and network faults. Anything else fails at once."""
    for attempt in range(len(waits) + 1):
        try:
            return call()
        except errors.APIError as exc:
            problem, retry = _describe(exc)
            # The details name the limit that was reached. They hold no key or user text.
            code, limits = exc.code, _quota_ids(exc)
            log.warning("AI service error %s %s", code, " ".join(limits), extra={"code": code, "limits": limits})
        except httpx.HTTPError:
            problem, retry = "The AI service could not be reached.", True
        if not retry or attempt == len(waits):
            log.error("AI call failed", extra={"problem": problem, "attempts": attempt + 1})
            raise AiError(problem, "ai_daily_limit" if "daily limit" in problem else "ai_unavailable")
        log.warning("AI call will be retried", extra={"problem": problem, "wait_seconds": waits[attempt]})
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


class GeminiLlm:
    def __init__(self, client: genai.Client, model: str):
        self.client, self.name = client, model

    def generate(self, instructions: str, content: str, schema: type[Schema]) -> tuple[Schema, Usage]:
        config = types.GenerateContentConfig(
            system_instruction=instructions,
            response_mime_type="application/json",
            response_json_schema=schema.model_json_schema(),
        )
        response = with_retries(
            lambda: self.client.models.generate_content(model=self.name, contents=content, config=config),
            waits=(1, 4),
        )
        counts = response.usage_metadata
        usage = Usage(
            (counts and counts.prompt_token_count) or 0,
            ((counts and counts.candidates_token_count) or 0) + ((counts and counts.thoughts_token_count) or 0),
        )
        try:
            return schema.model_validate_json(response.text or ""), usage
        except ValidationError as exc:
            raise InvalidOutput("The AI service gave an unreadable reply.") from exc


class GeminiEmbedder:
    def __init__(self, client: genai.Client, model: str, dimensions: int):
        self.client, self.name, self.dimensions = client, model, dimensions

    def embed_documents(self, title: str, texts: Sequence[str]) -> list[list[float]]:
        # Per-minute limits clear within a minute, so indexing waits longer than a user would.
        return self._embed([f"title: {title} | text: {text}" for text in texts], waits=(10, 30, 60, 60))

    def embed_question(self, text: str) -> list[float]:
        return self._embed([f"task: search result | query: {text}"], waits=(1, 4))[0]

    def _embed(self, texts: Sequence[str], waits: Sequence[float]) -> list[list[float]]:
        # gemini-embedding-2 takes its task from these prefixes. Each text needs its own
        # Content object; a plain list would be merged into one embedding.
        contents = [types.Content(parts=[types.Part(text=text)]) for text in texts]
        config = types.EmbedContentConfig(output_dimensionality=self.dimensions)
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
    return GeminiLlm(_client(), get_settings().llm_model)


def get_embedder() -> Embedder:
    settings = get_settings()
    return GeminiEmbedder(_client(), settings.embedding_model, settings.embedding_dimensions)
