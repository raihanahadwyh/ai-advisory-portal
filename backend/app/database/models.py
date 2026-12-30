import uuid
from datetime import datetime
from enum import StrEnum

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Role(StrEnum):
    """The two roles in the brief. Both ask questions and get recommendations."""

    ADMIN = "admin"  # also uploads and manages documents, and reads the query log
    PUBLIC = "public"


class DocumentStatus(StrEnum):
    """Only SEARCHABLE documents can reach the AI. The first four come before approval."""

    QUARANTINED = "quarantined"  # inspection has not finished, or a check could not run
    REJECTED = "rejected"
    REVIEW = "review"  # suspicious text needs a person
    SANITISING = "sanitising"
    READY = "ready"  # inspection passed
    PROCESSING = "processing"
    SEARCHABLE = "searchable"
    FAILED = "failed"


APPROVED_STATUSES = (
    DocumentStatus.READY, DocumentStatus.PROCESSING, DocumentStatus.SEARCHABLE, DocumentStatus.FAILED,
)  # fmt: skip


class Classification(StrEnum):
    TERBUKA = "terbuka"  # open. Only these are accepted, searched or sent to the AI provider
    # Documents stored before 28 December that nobody has confirmed as open. They are kept, but never used.
    TERHAD = "terhad"


class ExtractionMethod(StrEnum):
    TEXT = "text"  # the PDF's own text
    OCR = "ocr"  # read from the page image
    EMPTY = "empty"  # neither found any text


def _one_of(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(v.value) for v in values)})"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_one_of("role", Role), name="ck_users_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)  # stored in lower case
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10))
    consent_version: Mapped[str | None] = mapped_column(String(40))  # the notice they agreed to
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(_one_of("status", DocumentStatus), name="ck_documents_status"),
        CheckConstraint(_one_of("classification", Classification), name="ck_documents_classification"),
        # The database itself refuses a searchable document that was never approved.
        CheckConstraint(
            f"approved_at IS NOT NULL OR status NOT IN ({', '.join(repr(v.value) for v in APPROVED_STATUSES)})",
            name="ck_documents_approved",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))  # shown in citations
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_name: Mapped[str] = mapped_column(String(64), unique=True)
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    page_count: Mapped[int] = mapped_column(default=0)  # unknown until the file is validated
    status: Mapped[str] = mapped_column(String(20), default=DocumentStatus.QUARANTINED)
    stage: Mapped[str | None] = mapped_column(String(30))  # the step running now; empty when idle
    error_code: Mapped[str | None] = mapped_column(String(40))  # the interface words it in BM or English
    error: Mapped[str | None] = mapped_column(Text)
    warning: Mapped[str | None] = mapped_column(Text)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    # Governance
    classification: Mapped[str] = mapped_column(String(10), default=Classification.TERHAD)
    issuer: Mapped[str | None] = mapped_column(String(200))
    version: Mapped[str | None] = mapped_column(String(50))
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # set: never searched
    # Inspection
    sanitised_name: Mapped[str | None] = mapped_column(String(64))  # the copy without active content
    findings: Mapped[list] = mapped_column(JSONB, default=list)  # suspicious text awaiting review
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))  # empty: approved by the checks
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DocumentPage(Base):
    """Text of one PDF page and how it was obtained. Chunks will be cut from these rows."""

    __tablename__ = "document_pages"
    __table_args__ = (
        UniqueConstraint("document_id", "pdf_page", name="uq_document_pages_page"),
        CheckConstraint(_one_of("method", ExtractionMethod), name="ck_document_pages_method"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    pdf_page: Mapped[int]  # position in the file, starting at 1
    printed_page: Mapped[int | None]  # number printed on the page, when it can be inferred
    text: Mapped[str] = mapped_column(Text)
    method: Mapped[str] = mapped_column(String(10))
    ocr_confidence: Mapped[float | None]  # 0-100, reported by the OCR engine
    confirmed_blank: Mapped[bool] = mapped_column(default=False)  # a person checked that nothing is missing
    excluded: Mapped[bool] = mapped_column(default=False)  # left out of the index by a reviewer


class DocumentChunk(Base):
    """A searchable passage. It lies within one page and copies that page's numbers for citation."""

    __tablename__ = "document_chunks"
    __table_args__ = (UniqueConstraint("document_id", "pdf_page", "chunk_index", name="uq_document_chunks_position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    pdf_page: Mapped[int]
    printed_page: Mapped[int | None]
    chunk_index: Mapped[int]  # position within the page
    language: Mapped[str | None] = mapped_column(String(2))
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(768))  # null until embedded
    index_id: Mapped[str | None] = mapped_column(String(100))  # embedding model and passage size


class QueryLog(Base):
    """One row per AI request, whatever the outcome."""

    __tablename__ = "query_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    request_id: Mapped[str | None] = mapped_column(String(32))
    reference: Mapped[str] = mapped_column(String(32), unique=True, default=lambda: uuid.uuid4().hex)  # not guessable
    kind: Mapped[str] = mapped_column(String(20))  # question or recommendation
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id")
    )  # empty only in old entries, from before every request needed a login
    question: Mapped[str] = mapped_column(Text)  # identifiers masked
    answer: Mapped[str] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSONB)
    language: Mapped[str | None] = mapped_column(String(2))
    status: Mapped[str] = mapped_column(String(20))
    # question: answered, not_found, refused, error. recommendation: recommended, clarifying, no_match, refused, error
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("query_logs.id", ondelete="SET NULL")
    )  # the request this one continues
    model: Mapped[str | None] = mapped_column(String(100))
    latency_ms: Mapped[int]
    details: Mapped[dict] = mapped_column(JSONB)
    helpful: Mapped[bool | None]
    review: Mapped[str | None] = mapped_column(String(10))  # open or resolved


class AuditEvent(Base):
    """What was done to a document or the log, by whom. Holds no document text and no questions."""

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))  # empty: the system
    document_id: Mapped[int | None] = mapped_column(index=True)  # not a foreign key, so it outlives the document
    sha256: Mapped[str | None] = mapped_column(String(64))
    event: Mapped[str] = mapped_column(String(40))
    outcome: Mapped[str] = mapped_column(String(40))
    details: Mapped[dict] = mapped_column(JSONB)


class ProductRecord(Base):
    """The catalogue in use, written only by services/catalogue.py. Prices are in RM. Empty means not stated."""

    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(100))
    use_case: Mapped[str] = mapped_column(Text)
    setting: Mapped[str | None] = mapped_column(String(50))
    payload_kg: Mapped[float | None]
    runtime_hours: Mapped[float | None]
    lift: Mapped[bool | None]
    languages: Mapped[list[str] | None] = mapped_column(ARRAY(String(20)))
    price_min: Mapped[int | None]
    price_max: Mapped[int | None]
    price_per_site: Mapped[bool]
    lead_time_weeks: Mapped[int | None]
    primary_tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
    related_tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
    use_case_ms: Mapped[str | None] = mapped_column(Text)
    category_ms: Mapped[str | None] = mapped_column(String(120))


class CatalogueImport(Base):
    """Every catalogue that was put in use: the original file, the cleaned copy and the report. One is active."""

    __tablename__ = "catalogue_imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    active: Mapped[bool]
    filename: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64))
    tags_sha256: Mapped[str] = mapped_column(String(64))
    original: Mapped[bytes] = mapped_column(LargeBinary)
    cleaned: Mapped[str] = mapped_column(Text)
    report: Mapped[dict] = mapped_column(JSONB)
    # JSON, not JSONB, because it keeps the order of the purposes
    purposes: Mapped[dict] = mapped_column(JSON)  # as reviewed when this catalogue was approved
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))  # empty: the start-up or the command


class CatalogueDraft(Base):
    """An uploaded catalogue that waits for an administrator. Nothing in it is used. There is at most one."""

    __tablename__ = "catalogue_drafts"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    filename: Mapped[str] = mapped_column(String(255))
    original: Mapped[bytes] = mapped_column(LargeBinary)
    suggested: Mapped[dict] = mapped_column(JSON)  # purposes proposed by AI, not reviewed yet
