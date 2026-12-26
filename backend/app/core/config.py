"""All settings come from environment variables. Nothing else reads the environment."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

PLACEHOLDER = "change-me"
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore", hide_input_in_errors=True)

    app_env: Literal["development", "test", "production"] = "development"

    postgres_user: str = "portal"
    postgres_password: SecretStr
    postgres_db: str = "portal"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    jwt_secret: SecretStr
    session_minutes: int = 60

    admin_email: str
    admin_password: SecretStr
    public_email: str
    public_password: SecretStr

    catalogue_file: Path = REPO_ROOT / "data" / "catalogue.csv"
    product_tags_file: Path = REPO_ROOT / "data" / "product_tags.json"
    storage_dir: Path = REPO_ROOT / "storage" / "documents"
    max_upload_mb: int = 300
    max_pages: int = 1000

    # A page with fewer letters and digits than this is sent to OCR.
    ocr_min_characters: int = 100
    # OCR below this confidence is discarded as noise (decorative covers score 43-55).
    ocr_min_confidence: float = 60
    ocr_languages: str = "eng+msa"
    ocr_dpi: int = 200
    ocr_timeout_seconds: int = 60

    # AI provider. Without a key the portal runs, but documents are not searchable.
    gemini_api_key: SecretStr | None = None
    # Defaults are chosen to fit the free tier. Reported limits, December 2026: Flash-Lite 500 requests
    # a day (Flash only 20), and embeddings 1,000 texts a day, where every passage and question counts.
    llm_model: str = "gemini-3.5-flash-lite"
    embedding_model: str = "gemini-embedding-2"
    embedding_dimensions: int = 768  # fixed by the database column
    embedding_batch_size: int = 20
    embedding_tokens_per_minute: int = 25_000  # free limit is about 30,000; set 0 to switch pacing off
    chunk_characters: int = 2400  # about one page; the official documents give 583 passages
    min_similarity: float = 0.3  # a coarse floor; the model still judges whether evidence answers the question
    ai_requests_per_minute: int = 10  # for each user

    @field_validator("gemini_api_key", mode="before")
    @classmethod
    def placeholder_key_means_none(cls, value: object) -> object:
        return None if value in ("", PLACEHOLDER) else value

    @model_validator(mode="after")
    def reject_weak_secrets(self) -> "Settings":
        for name in ("postgres_password", "jwt_secret", "admin_password", "public_password"):
            if getattr(self, name).get_secret_value() in ("", PLACEHOLDER):
                raise ValueError(f"Set {name.upper()} in .env (it is empty or still '{PLACEHOLDER}')")
        if len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must have at least 32 characters")
        for name in ("admin_password", "public_password"):
            if len(getattr(self, name).get_secret_value()) < 10:
                raise ValueError(f"{name.upper()} must have at least 10 characters")
        return self

    @property
    def index_id(self) -> str:
        """Stored with each passage. If it changes, old passages are no longer comparable and are rebuilt."""
        return f"{self.embedding_model}:{self.chunk_characters}"

    @property
    def database_url(self) -> URL:
        # URL.create escapes special characters in the password.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
