from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.database.models import DocumentStatus, ExtractionMethod, Role


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    email: str
    role: Role


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    original_filename: str
    size_bytes: int
    page_count: int
    status: DocumentStatus
    error: str | None
    warning: str | None
    created_at: datetime
    pages_by_method: dict[ExtractionMethod, int] = {}
    chunks_indexed: int = 0
    chunks_total: int = 0


class PageOut(BaseModel):
    pdf_page: int
    printed_page: int | None
    method: ExtractionMethod
    ocr_confidence: float | None
    text: str


class HealthOut(BaseModel):
    status: str
    database: str


class QuestionIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class CitationOut(BaseModel):
    number: int
    document: str
    pdf_page: int
    printed_page: int | None
    excerpt: str


class StatementOut(BaseModel):
    text: str
    citations: list[int]


class AnswerOut(BaseModel):
    status: Literal["answered", "not_found", "refused"]
    language: Literal["ms", "en"]
    message: str | None  # set when there is no answer
    statements: list[StatementOut]
    citations: list[CitationOut]


class LogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    request_id: str | None
    kind: str
    user: str
    question: str
    answer: str
    sources: list[dict]
    language: str | None
    status: str
    model: str | None
    latency_ms: int


class LogPage(BaseModel):
    total: int
    items: list[LogOut]


class RecommendationIn(BaseModel):
    need: str = Field(min_length=2, max_length=1000)
    clarification_of: int | None = None  # set when answering a clarifying question


class ProductOut(BaseModel):
    id: str
    name: str
    category: str
    reason: str
    met: list[str]  # the stated requirements it meets, written by code
    price: str
    lead_time_weeks: int
    unmet: list[str]  # always written by code, never by the model
    unmet_preferences: list[str]
    # Catalogue facts, for the card and the details view
    use_case: str
    setting: str
    payload_kg: float
    runtime_hours: float
    lift: bool
    languages: list[str]


class RecommendationOut(BaseModel):
    status: Literal["recommended", "clarifying", "no_match", "refused"]
    language: Literal["ms", "en"]
    message: str | None
    clarification_id: int | None = None
    understood: list[str]
    exact: list[ProductOut]
    partial: list[ProductOut]
