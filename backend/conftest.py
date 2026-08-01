from collections.abc import Iterator

import pytest
import sqlalchemy
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from kda.features.mastery import (
    MasteryBackend,
    MasteryBackendUnavailableError,
    detect_mastery_backend,
)
from kda.platform.config import get_settings
from kda.platform.database import Base, get_engine

# Database-backed tests run against a database of their own, never the development one.
# They truncate between cases, and pointing that at the working database destroys real data:
# a `pytest` run once wiped a 46-minute fit out of `bkt_parameters`. The suite must be safe
# to run at any moment, including in the middle of a demo.
TEST_DATABASE_SUFFIX = "_test"


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    _skip_marked(items, "requires_working_pybkt", _mastery_backend_skip_reason())
    _skip_marked(items, "requires_database", _database_skip_reason())


def _skip_marked(items: list[pytest.Item], marker: str, reason: str | None) -> None:
    if reason is None:
        return
    skip = pytest.mark.skip(reason=reason)
    for item in items:
        if marker in item.keywords:
            item.add_marker(skip)


def _mastery_backend_skip_reason() -> str | None:
    try:
        backend = detect_mastery_backend()
    except MasteryBackendUnavailableError:
        return "pyBKT is not installed"
    if backend is MasteryBackend.COMPILED:
        return None
    return (
        "the installed pyBKT has no compiled E-step, so its EM produces NaN; "
        "run the backend on Linux"
    )


def _database_skip_reason() -> str | None:
    try:
        with get_engine().connect():
            return None
    except sqlalchemy.exc.SQLAlchemyError as exc:
        return (
            f"no database at the configured URL ({type(exc).__name__}); "
            "run docker compose up -d postgres"
        )


def _test_database_url() -> str:
    configured = str(get_settings().database_url)
    base, _, name = configured.rpartition("/")
    return f"{base}/{name}{TEST_DATABASE_SUFFIX}"


@pytest.fixture(scope="session")
def test_engine() -> Iterator[Engine]:
    """An engine bound to a throwaway database, created on demand and dropped at the end."""
    configured = str(get_settings().database_url)
    administrative = create_engine(configured, isolation_level="AUTOCOMMIT")
    target = configured.rpartition("/")[2] + TEST_DATABASE_SUFFIX

    with administrative.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{target}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{target}"'))

    engine = create_engine(_test_database_url(), future=True)
    Base.metadata.create_all(engine)
    yield engine

    engine.dispose()
    with administrative.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{target}" WITH (FORCE)'))
    administrative.dispose()


@pytest.fixture
def db_session(test_engine: Engine) -> Iterator[Session]:
    """A session on the throwaway database, emptied after each test."""
    with Session(test_engine) as session:
        yield session
        session.rollback()
    with test_engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(text(f'TRUNCATE TABLE "{table.name}" CASCADE'))
