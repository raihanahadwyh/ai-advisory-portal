"""Public facts about the service, and feedback on results."""

from collections import Counter

from fastapi import APIRouter

from app.ai.recommender.purposes import current
from app.api.deps import CurrentUser, Db
from app.core.config import get_settings
from app.schemas.api import FeedbackIn, PurposeOut, ServiceOut
from app.services.catalogue import active_import
from app.services.query_log import give_feedback
from app.services.recommendations import all_products

router = APIRouter(prefix="/api", tags=["service"])


@router.get("/service")
def about(db: Db) -> ServiceOut:
    settings = get_settings()
    products = all_products(db)
    catalogue, in_use = active_import(db), current().purposes
    served = {tag for p in products for tag in p.primary_tags}
    in_use = {tag: p for tag, p in in_use.items() if tag in served}
    examples = [p.example.model_dump() for p in in_use.values() if p.example]
    return ServiceOut(
        contact_email=settings.contact_email,
        contact_phone=settings.contact_phone,
        log_retention_days=settings.log_retention_days,
        max_upload_mb=settings.max_upload_mb,
        max_pages=settings.max_pages,
        products=len(products),
        categories=dict(Counter(p.category for p in products)),
        examples=examples[-3:],
        catalogue_loaded_on=catalogue.created_at if catalogue else None,
        purposes=[PurposeOut(key=tag, en=p.en, ms=p.ms) for tag, p in in_use.items()],
    )


@router.post("/feedback", status_code=204)
def feedback(body: FeedbackIn, db: Db, user: CurrentUser) -> None:
    give_feedback(db, user, body.reference, body.helpful)
