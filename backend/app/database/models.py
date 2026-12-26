from datetime import datetime
from enum import StrEnum

from pgvector.sqlalchemy import Vector
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Role(StrEnum):
    ADMIN = "admin"
    PUBLIC = "public"


class DocumentStatus(StrEnum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    EXTRACTED = "extracted"  # page text is stored, but there is no AI key to index it
    INDEXING = "indexing"
    INDEXED = "indexed"  # searchable
    FAILED = "failed"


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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (CheckConstraint(_one_of("status", DocumentStatus), name="ck_documents_status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))  # shown in citations
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_name: Mapped[str] = mapped_column(String(64), unique=True)
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    page_count: Mapped[int]
    status: Mapped[str] = mapped_column(String(20), default=DocumentStatus.UPLOADED)
    error: Mapped[str | None] = mapped_column(Text)
    warning: Mapped[str | None] = mapped_column(Text)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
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
    kind: Mapped[str] = mapped_column(String(20))  # question or recommendation
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    question: Mapped[str] = mapped_column(Text)  # identifiers masked
    answer: Mapped[str] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSONB)
    language: Mapped[str | None] = mapped_column(String(2))
    status: Mapped[str] = mapped_column(String(20))
    # question: answered, not_found, refused, error. recommendation: recommended, clarifying, no_match, refused, error
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("query_logs.id"))  # the request this reply clarifies
    model: Mapped[str | None] = mapped_column(String(100))
    latency_ms: Mapped[int]
    details: Mapped[dict] = mapped_column(JSONB)


class ProductRecord(Base):
    """The official catalogue, copied from data/catalogue.csv at every start. Prices are in RM."""

    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(100))
    use_case: Mapped[str] = mapped_column(Text)
    setting: Mapped[str] = mapped_column(String(50))
    payload_kg: Mapped[float]
    runtime_hours: Mapped[float]
    lift: Mapped[bool]
    languages: Mapped[list[str]] = mapped_column(ARRAY(String(2)))
    price_min: Mapped[int]
    price_max: Mapped[int]
    price_per_site: Mapped[bool]
    lead_time_weeks: Mapped[int]
    primary_tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
    related_tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
