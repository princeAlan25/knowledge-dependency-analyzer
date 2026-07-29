import pytest
import sqlalchemy

from kda.features.mastery import (
    MasteryBackend,
    MasteryBackendUnavailableError,
    detect_mastery_backend,
)
from kda.platform.database import get_engine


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
