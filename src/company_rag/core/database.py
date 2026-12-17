"""Lazy database connections; explicit migrations own schema changes."""

from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from company_rag.core.config import AuthSettings


@lru_cache
def session_factory():
    settings = AuthSettings()
    engine = create_engine(settings.database_url.get_secret_value(), pool_pre_ping=True, echo=False)
    return sessionmaker(engine, expire_on_commit=False)


def get_db():
    with session_factory()() as session:
        yield session


def close_database() -> None:
    if session_factory.cache_info().currsize:
        session_factory().kw["bind"].dispose()
        session_factory.cache_clear()
