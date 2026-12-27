from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        hide_parameters=True,  # otherwise a database error writes the question into the server log
        connect_args={"connect_timeout": 5, "options": "-c statement_timeout=30000"},
    )


def new_session() -> Session:
    return sessionmaker(get_engine(), expire_on_commit=False)()


def get_db() -> Iterator[Session]:
    """One session per request. Services commit; anything uncommitted is rolled back."""
    with new_session() as session:
        yield session
