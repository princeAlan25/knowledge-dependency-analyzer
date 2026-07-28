from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from kda.platform.config import get_settings


class Base(DeclarativeBase):
    """Declarative base every feature slice's tables inherit, and Alembic's autogenerate target."""


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(str(get_settings().database_url), future=True)


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


@contextmanager
def session_scope() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
