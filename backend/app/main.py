import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.api import auth, documents, logs, questions, recommendations
from app.api.deps import Db
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.core.logging import RequestLogMiddleware, configure_logging
from app.database.session import new_session
from app.schemas.api import HealthOut
from app.services.documents import fail_interrupted, mark_outdated
from app.services.recommendations import sync_catalogue
from app.services.users import seed_accounts


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    with new_session() as db:
        seed_accounts(db, get_settings())
        fail_interrupted(db)
        sync_catalogue(db)
        mark_outdated(db)
    logging.getLogger("app").info("started", extra={"environment": get_settings().app_env})
    yield


def create_app() -> FastAPI:
    production = get_settings().app_env == "production"
    app = FastAPI(
        title="AI Advisory Portal",
        lifespan=lifespan,
        docs_url=None if production else "/api/docs",
        openapi_url=None if production else "/api/openapi.json",
        redoc_url=None,
    )
    app.add_middleware(RequestLogMiddleware)
    install_error_handlers(app)
    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(questions.router)
    app.include_router(recommendations.router)
    app.include_router(logs.router)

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
