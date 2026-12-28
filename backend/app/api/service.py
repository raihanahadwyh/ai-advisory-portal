"""Public facts about the service, and feedback on results."""

from collections import Counter

from fastapi import APIRouter

from app.ai.recommender.texts import TAG_NAMES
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
    catalogue = active_import(db)
    return ServiceOut(
        contact_email=settings.contact_email,
        contact_phone=settings.contact_phone,
        log_retention_days=settings.log_retention_days,
        max_upload_mb=settings.max_upload_mb,
        max_pages=settings.max_pages,
        products=len(products),
        categories=dict(Counter(p.category for p in products)),
        catalogue_loaded_on=catalogue.created_at if catalogue else None,
        purposes=[PurposeOut(key=tag, **names) for tag, names in TAG_NAMES.items()],
    )


@router.post("/feedback", status_code=204)
def feedback(body: FeedbackIn, db: Db, user: CurrentUser) -> None:
    give_feedback(db, user, body.reference, body.helpful)
