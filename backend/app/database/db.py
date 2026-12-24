from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache
def engine():
    return create_engine(get_settings().database_url, pool_pre_ping=True)


@lru_cache
def _factory():
    return sessionmaker(engine(), expire_on_commit=False)


def new_session() -> Session:
    return _factory()()


def get_db():
    with new_session() as session:
        yield session
