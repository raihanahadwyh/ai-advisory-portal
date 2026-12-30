from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.recommender.ranking import MatchClass, Needs, Requirement, Result
from app.database.models import Classification, DocumentStatus, ExtractionMethod, Role


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    email: str
    role: Role
    notice: str | None  # the version of the notice that still has to be accepted


class ConsentIn(BaseModel):
    version: str = Field(max_length=40)


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    original_filename: str
    size_bytes: int
    page_count: int
    status: DocumentStatus
    stage: str | None
    error_code: str | None
    error: str | None
    warning: str | None
    classification: Classification
    issuer: str | None
    version: str | None
    superseded_at: datetime | None
    created_at: datetime
    approved_at: datetime | None
    uploaded_by: str = ""  # role and number; never an email address
    pages_by_method: dict[ExtractionMethod, int] = {}
    unread_pages: list[int] = []
    excluded_pages: list[int] = []
    chunks_indexed: int = 0
    chunks_total: int = 0


class DocumentChanges(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    issuer: str | None = Field(default=None, max_length=200)
    version: str | None = Field(default=None, max_length=50)
    classification: Literal[Classification.TERBUKA] | None = None  # confirms that an older document is open
    superseded: bool | None = None


class RestartIn(BaseModel):
    scope: Literal["continue", "inspect", "read", "unread"] = "continue"


class ReviewIn(BaseModel):
    decision: Literal["approve", "exclude_pages", "reject"]


class BlankPagesIn(BaseModel):
    pages: list[int] = Field(min_length=1, max_length=1000)


class FindingOut(BaseModel):
    page: int | None
    place: str
    kind: str
    ocr: bool
    excerpt: str


class AuditOut(BaseModel):
    created_at: datetime
    actor: str  # role and number, or "system"
    event: str
    outcome: str
    details: dict


class DocumentRef(BaseModel):
    """What a reader may know about a document they are allowed to search."""

    id: int
    name: str
    issuer: str | None
    version: str | None


class SearchableOut(DocumentRef):
    example: dict[Literal["en", "ms"], str] | None = None  # a question to start with, for the supplied documents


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
    document_ids: list[int] | None = Field(default=None, max_length=50)


class PassageOut(BaseModel):
    text: str
    highlights: list[tuple[int, int]]  # the words that support the statements


class CitationOut(BaseModel):
    number: int
    document_id: int
    document: str
    issuer: str | None
    version: str | None
    pdf_page: int
    printed_page: int | None
    passages: list[PassageOut]


class StatementOut(BaseModel):
    text: str
    citations: list[int]


class AnswerOut(BaseModel):
    saved_at: datetime | None = None  # set when the AI service failed and an earlier result is used
    reference: str = ""
    status: Literal["answered", "not_found", "refused"]
    language: Literal["ms", "en"]
    message: str | None  # set when there is no answer
    intro: str | None
    statements: list[StatementOut]
    citations: list[CitationOut]
    not_covered: list[str]  # parts of the question without evidence
    searched: list[DocumentRef]
    separate: list[DocumentRef]  # other documents with their own, different answer
    verified: bool  # a second check compared every statement with its passages
    left_out: bool = False  # a statement was removed, because that check did not accept it


class FeedbackIn(BaseModel):
    reference: str = Field(min_length=32, max_length=32)
    helpful: bool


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
    helpful: bool | None
    review: str | None


class LogReviewIn(BaseModel):
    review: Literal["open", "resolved"] | None


class LogPage(BaseModel):
    total: int
    items: list[LogOut]


class RecommendationIn(BaseModel):
    need: str = Field(min_length=2, max_length=1000)
    clarification_of: str | None = Field(default=None, max_length=32)  # set when answering a clarifying question
    category: str | None = Field(default=None, max_length=20)  # set when the answer is a suggested reply


class RequirementsIn(BaseModel):
    needs: Needs


class CriterionOut(BaseModel):
    label: str
    result: Result
    detail: str  # the catalogue fact behind the result
    preferred: bool


class ProductOut(BaseModel):
    id: str
    name: str
    category: str
    match: MatchClass
    count: str  # "Meets 2 of 2". The count and the gap are written by code
    reason: str
    gap: str | None  # the main one
    criteria: list[CriterionOut]
    price: str
    # Empty: the catalogue does not say.
    lead_time_weeks: int | None
    use_case: str
    setting: str | None
    payload_kg: float | None
    runtime_hours: float | None
    lift: bool | None
    languages: list[str] | None
    use_case_ms: str | None  # empty: the pages use their own word list, or English
    category_ms: str | None


class RequirementOut(BaseModel):
    key: Requirement
    tags: list[str]
    label: str
    state: Literal["stated", "preferred", "assumed"]
    basis: str | None  # the user's words behind an assumption


class ExplanationOut(BaseModel):
    kind: Literal["out_of_range", "no_evidence", "combination"]
    text: str


class QuickReplyOut(BaseModel):
    key: str
    label: str


class RecommendationOut(BaseModel):
    saved_at: datetime | None = None  # set when the AI service failed and an earlier result is used
    reference: str = ""
    status: Literal["recommended", "clarifying", "no_match", "refused"]
    outcome: str
    language: Literal["ms", "en"]
    message: str | None
    lead: str | None  # names the need and the first product
    request: str | None  # as stored, with identifiers masked
    requirements: list[RequirementOut]
    needs: Needs | None  # the same requirements, ready to be edited and sent back
    products: list[ProductOut]
    explanation: list[ExplanationOut]
    relaxed: Needs | None
    relaxed_without: list[str]
    quick_replies: list[QuickReplyOut]


class PurposeOut(BaseModel):
    key: str
    ms: str
    en: str


class TwoLanguages(BaseModel):
    en: str
    ms: str


class IssueOut(BaseModel):
    level: Literal["error", "warning", "corrected"]
    code: str
    row: int | None
    column: str | None
    original: str | None
    problem: TwoLanguages
    action: TwoLanguages


class CheckOut(BaseModel):
    """What was found in an uploaded CSV."""

    filename: str
    verdict: Literal["READY", "NEEDS APPROVAL", "REJECTED"]
    rows: int
    rows_valid: int
    missing_values: int
    duplicates: int
    errors: int
    warnings: int
    corrected: int
    issues: list[IssueOut]


class CatalogueProductOut(BaseModel):
    id: str
    name: str
    category: str
    category_ms: str | None
    use_case: str
    use_case_ms: str | None
    purposes: list[TwoLanguages]


class DraftProductOut(BaseModel):
    """A product whose purpose nobody has reviewed yet."""

    row: int
    id: str
    name: str
    use_case: str
    suggested: str | None  # by AI


class DraftOut(BaseModel):
    id: int
    check: CheckOut
    ready_products: int
    new_products: list[DraftProductOut]
    purposes: list[PurposeOut]
    suggestions: Literal["complete", "partial", "failed"] | None


class CatalogueOut(BaseModel):
    filename: str | None
    loaded_on: datetime | None
    approved_by: str | None
    products: list[CatalogueProductOut]
    draft: DraftOut | None
    rejected: CheckOut | None = None  # the file just uploaded had an error, so it was not kept


class ApproveCatalogueIn(BaseModel):
    choices: dict[str, str | None] = Field(default={}, max_length=5000)  # product ID: purpose, or empty to leave it out
    warnings_accepted: bool = False


class ServiceOut(BaseModel):
    """Public facts about the service. Contact details are empty until the agency provides them."""

    contact_email: str | None
    contact_phone: str | None
    log_retention_days: int
    max_upload_mb: int
    max_pages: int
    products: int
    categories: dict[str, int]
    examples: list[dict[Literal["en", "ms"], str]]  # requests that a user can click
    catalogue_loaded_on: datetime | None
    purposes: list[PurposeOut]
