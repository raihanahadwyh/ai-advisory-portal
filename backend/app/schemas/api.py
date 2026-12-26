from datetime import datetime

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


class PageOut(BaseModel):
    pdf_page: int
    printed_page: int | None
    method: ExtractionMethod
    ocr_confidence: float | None
    text: str


class HealthOut(BaseModel):
    status: str
    database: str
