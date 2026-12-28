"""Puts a checked catalogue into use. A file with a mistake never replaces the one in use or stops the portal."""

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.ai.recommender.catalogue import Product, read_catalogue
from app.core.config import get_settings
from app.csv_import.pipeline import Cleaned, to_csv
from app.database.models import CatalogueImport, ProductRecord

log = logging.getLogger("app.catalogue")


@dataclass
class Candidate:
    """A file that was checked, but is not in use yet."""

    original: bytes
    tags_sha256: str
    cleaned: Cleaned
    products: list[Product]

    @property
    def report(self):
        return self.cleaned.report


def check_file(path: Path) -> Candidate:
    original, tags = path.read_bytes(), get_settings().product_tags_file.read_bytes()
    cleaned, products = read_catalogue(path.name, original, tags)
    return Candidate(original, hashlib.sha256(tags).hexdigest(), cleaned, products)


def active_import(db: Session) -> CatalogueImport | None:
    return db.scalar(select(CatalogueImport).where(CatalogueImport.active))


def in_use(db: Session, candidate: Candidate) -> bool:
    active = active_import(db)
    return active is not None and (active.sha256, active.tags_sha256) == (
        candidate.report.sha256, candidate.tags_sha256,
    )  # fmt: skip


def put_in_use(db: Session, candidate: Candidate) -> None:
    """All or nothing: one transaction replaces the products and records where they came from."""
    if not candidate.report.importable:
        raise ValueError("A rejected catalogue cannot be used")
    db.execute(delete(ProductRecord))
    db.execute(update(CatalogueImport).where(CatalogueImport.active).values(active=False))
    db.add_all(ProductRecord(**product.model_dump(mode="json")) for product in candidate.products)
    db.add(
        CatalogueImport(
            active=True,
            filename=candidate.report.filename,
            sha256=candidate.report.sha256,
            tags_sha256=candidate.tags_sha256,
            original=candidate.original,
            cleaned=to_csv(candidate.cleaned.records),
            report=candidate.report.model_dump(mode="json"),
        )
    )
    db.commit()
    log.info("catalogue in use", extra={"products": len(candidate.products)})


def load_at_start(db: Session) -> None:
    """The first catalogue is loaded by itself if it is clean. After that, a changed file waits for a person."""
    try:
        candidate = check_file(get_settings().catalogue_file)
    except OSError as exc:
        log.error(f"catalogue not read ({type(exc).__name__}). The products already loaded stay in use")
        return
    if in_use(db, candidate):
        return
    if active_import(db) is None and candidate.report.verdict == "READY":
        put_in_use(db, candidate)
        return
    log.warning(
        f"catalogue.csv or product_tags.json changed and is not in use yet: {candidate.report.verdict}. "
        "The products already loaded stay in use. See: python -m app.cli catalogue"
    )
