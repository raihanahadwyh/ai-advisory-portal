"""Puts a checked catalogue into use. A file with a mistake never replaces the one in use or stops the portal.

An upload becomes a draft: checked, with purposes that AI suggests. Nothing in it is used until an
administrator approves.
"""

import logging
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.ai.gemini import Llm
from app.ai.recommender import purposes
from app.ai.recommender.catalogue import Product, read_catalogue
from app.ai.recommender.purposes import Purposes
from app.ai.recommender.suggest import Outcome, suggest
from app.ai.workflow import Trace
from app.core.config import get_settings
from app.core.errors import AppError
from app.csv_import.pipeline import Cleaned, to_csv
from app.csv_import.reader import MAX_BYTES
from app.csv_import.report import Report
from app.database.models import CatalogueDraft, CatalogueImport, ProductRecord, User
from app.services import audit

log = logging.getLogger("app.catalogue")


@dataclass
class Candidate:
    """A file that was checked, but is not in use yet."""

    original: bytes
    cleaned: Cleaned
    products: list[Product]
    unknown: list[tuple[int, dict]]  # rows whose purpose nobody has reviewed
    purposes: Purposes

    @property
    def report(self) -> Report:
        return self.cleaned.report

    @property
    def usable(self) -> bool:
        return self.report.importable and bool(self.products)


def active_import(db: Session) -> CatalogueImport | None:
    return db.scalar(select(CatalogueImport).where(CatalogueImport.active))


def purposes_in_use(db: Session) -> Purposes:
    """Only those of the catalogue in use. The recommender must not know any other."""
    active = active_import(db)
    return Purposes.model_validate(active.purposes) if active and active.purposes else purposes.supplied()


def reviewed_purposes(db: Session) -> Purposes:
    """Everything that people have already reviewed: with the catalogue in use, and in the supplied file."""
    return purposes_in_use(db).also(purposes.supplied())


def check(db: Session, filename: str, original: bytes, reviewed: Purposes | None = None) -> Candidate:
    reviewed = reviewed or reviewed_purposes(db)
    cleaned, products, unknown = read_catalogue(filename, original, reviewed)
    for line, record in unknown:
        cleaned.report.warn("no_purpose", line, "use_case", record["use_case"])
    if cleaned.report.importable:
        new = {record["id"] for record in cleaned.records}
        gone = [i for i in db.scalars(select(ProductRecord.id).order_by(ProductRecord.id)) if i not in new]
        if gone:
            cleaned.report.warn("products_gone", n=len(gone), list=", ".join(gone[:20]) + ("..." if gone[20:] else ""))
    return Candidate(original, cleaned, products, unknown, reviewed)


def in_use(db: Session, candidate: Candidate) -> bool:
    active = active_import(db)
    return active is not None and active.sha256 == candidate.report.sha256


def put_in_use(db: Session, candidate: Candidate, user: User | None = None) -> None:
    """All or nothing: one transaction replaces the products and records where they came from."""
    if not candidate.usable:
        raise ValueError("A rejected catalogue cannot be used")
    db.execute(delete(ProductRecord))
    db.execute(update(CatalogueImport).where(CatalogueImport.active).values(active=False))
    db.execute(delete(CatalogueDraft))
    db.add_all(ProductRecord(**product.model_dump(mode="json")) for product in candidate.products)
    db.add(
        CatalogueImport(
            active=True,
            filename=candidate.report.filename,
            sha256=candidate.report.sha256,
            tags_sha256="",
            original=candidate.original,
            cleaned=to_csv(candidate.cleaned.records),
            report=candidate.report.model_dump(mode="json"),
            purposes=candidate.purposes.only(candidate.products).model_dump(mode="json"),
            approved_by=user.id if user else None,
        )
    )
    counts = {"products": len(candidate.products), "warnings": candidate.report.count("warning")}
    audit.record(db, "catalogue_replaced", "in_use", None, user, sha256=candidate.report.sha256, **counts)
    db.commit()


def load_at_start(db: Session) -> None:
    """The first catalogue is loaded by itself if it is clean. After that, only a person replaces it."""
    path = get_settings().catalogue_file
    try:
        candidate = check(db, path.name, path.read_bytes())
    except (OSError, ValueError) as exc:  # a missing file, or purposes that cannot be read
        log.error(f"catalogue not read ({type(exc).__name__}). The products already loaded stay in use")
        return
    if active_import(db) is None:
        if candidate.usable and (candidate.report.verdict == "READY" or _same_as_before(db, candidate)):
            put_in_use(db, candidate)
            return
    elif _same_as_before(db, candidate):
        return
    log.warning(
        f"{path.name} is not in use yet: {candidate.report.verdict}. The products already loaded stay in use. "
        "See: python -m app.cli catalogue"
    )


def _same_as_before(db: Session, candidate: Candidate) -> bool:
    """This very file was approved earlier, so its warnings are known."""
    seen = select(CatalogueImport.id).where(CatalogueImport.sha256 == candidate.report.sha256)
    return db.scalar(seen.limit(1)) is not None


# Uploads by an administrator


def upload(
    db: Session, llm: Llm | None, user: User, filename: str, original: bytes
) -> tuple[Candidate, Outcome | None]:
    """Checks the file. If it can be used, keeps it as the only draft."""
    if len(original) > MAX_BYTES:
        raise AppError(413, "csv_too_large", "The CSV file is too large.", max=MAX_BYTES // 1024 // 1024)
    candidate = check(db, Path(filename.replace("\\", "/")).name[:255], original)
    db.execute(delete(CatalogueDraft))
    outcome: Outcome | None = None
    if candidate.report.importable:
        suggested = Purposes(purposes={})
        if candidate.unknown:
            records, trace = [record for _, record in candidate.unknown], Trace()
            if llm is None:
                outcome = "failed"
            else:
                suggested, outcome = suggest(llm, records, candidate.purposes, trace)
            if trace.problems:
                log.warning("; ".join(trace.problems))
        db.add(
            CatalogueDraft(
                uploaded_by=user.id, filename=candidate.report.filename, original=original,
                suggested=suggested.model_dump(mode="json"),
            )
        )  # fmt: skip
    audit.record(
        db, "catalogue_uploaded", candidate.report.verdict.lower().replace(" ", "_"), None, user,
        sha256=candidate.report.sha256, rows=candidate.report.rows,
    )  # fmt: skip
    db.commit()
    return candidate, outcome


def current_draft(db: Session) -> tuple[CatalogueDraft, Candidate, Purposes] | None:
    """Checked again every time, so an old draft is judged by today's rules."""
    draft = db.scalar(select(CatalogueDraft))
    if draft is None:
        return None
    return draft, check(db, draft.filename, draft.original), Purposes.model_validate(draft.suggested)


def discard(db: Session, user: User) -> None:
    db.execute(delete(CatalogueDraft))
    audit.record(db, "catalogue_uploaded", "discarded", None, user)
    db.commit()


def approve(db: Session, user: User, draft_id: int, choices: dict[str, str | None], accepted: bool) -> None:
    """choices: the purpose for each new product, or None to leave the product out."""
    found = current_draft(db)
    if found is None or found[0].id != draft_id:
        raise AppError(404, "not_found", "This upload is no longer waiting.")
    draft, candidate, suggested = found
    if candidate.report.needs_a_person and not accepted:
        raise AppError(422, "warnings_not_accepted", "Read and accept the warnings first.")
    known = suggested.also(candidate.purposes)
    reviews = []
    for _, record in candidate.unknown:
        chosen = choices.get(record["id"])
        if chosen is None:
            continue
        if chosen not in known.purposes:
            raise AppError(422, "invalid_request", "Choose a purpose from the list.")
        review = suggested.find(record["use_case"])
        base = review.model_dump() if review else {"use_case": record["use_case"], "related": []}
        base |= {"primary": [chosen], "related": [k for k in base["related"] if k != chosen]}
        reviews.append(base)
    reviewed = Purposes.model_validate(known.model_dump() | {"products": reviews}).also(candidate.purposes)
    final = check(db, draft.filename, draft.original, reviewed)
    if not final.usable:
        raise AppError(422, "no_usable_products", "Choose a purpose for at least one product.")
    put_in_use(db, final, user)
