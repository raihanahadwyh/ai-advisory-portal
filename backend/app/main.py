import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.api import auth, catalogue, documents, logs, questions, recommendations, service
from app.api.deps import Db
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.core.logging import RequestLogMiddleware, configure_logging
from app.core.upload_limit import UploadLimitMiddleware
from app.database.session import new_session
from app.schemas.api import HealthOut
from app.services.catalogue import load_at_start
from app.services.documents import fail_interrupted, mark_outdated, name_known_copies, retry_quarantined
from app.services.query_log import delete_expired
from app.services.users import seed_accounts


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    with new_session() as db:
        seed_accounts(db, get_settings())
        fail_interrupted(db)
        load_at_start(db)
        mark_outdated(db)
        name_known_copies(db)
        delete_expired(db)
    stop = threading.Event()
    if every := get_settings().quarantine_retry_seconds:
        threading.Thread(target=retry_quarantined, args=(stop, every), daemon=True).start()
    if get_settings().app_env != "test":
        threading.Thread(target=_delete_expired_daily, args=(stop,), daemon=True).start()
    logging.getLogger("app").info("started", extra={"environment": get_settings().app_env})
    yield
    stop.set()


def _delete_expired_daily(stop: threading.Event) -> None:
    while not stop.wait(24 * 60 * 60):
        with new_session() as db:
            delete_expired(db)


def create_app() -> FastAPI:
    production = get_settings().app_env == "production"
    app = FastAPI(
        title="AI Advisory Portal",
        lifespan=lifespan,
        docs_url=None if production else "/api/docs",
        openapi_url=None if production else "/api/openapi.json",
        redoc_url=None,
    )
    app.add_middleware(UploadLimitMiddleware)
    app.add_middleware(RequestLogMiddleware)  # added last, so it runs first and logs refused uploads too
    install_error_handlers(app)
    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(questions.router)
    app.include_router(recommendations.router)
    app.include_router(logs.router)
    app.include_router(catalogue.router)
    app.include_router(service.router)

    @app.get("/api/health")
    def health(response: Response, db: Db) -> HealthOut:
        try:
            db.execute(text("SELECT 1"))
        except OperationalError:
            response.status_code = 503
            return HealthOut(status="degraded", database="unavailable")
        return HealthOut(status="ok", database="ok")

    return app


app = create_app()
