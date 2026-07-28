import pytest

from kda.features.mastery import (
    MasteryBackend,
    MasteryBackendUnavailableError,
    detect_mastery_backend,
)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    try:
        backend = detect_mastery_backend()
    except MasteryBackendUnavailableError:
        reason = "pyBKT is not installed"
    else:
        if backend is MasteryBackend.COMPILED:
            return
        reason = (
            "the installed pyBKT has no compiled E-step, so its EM produces NaN; "
            "run the backend on Linux"
        )

    skip = pytest.mark.skip(reason=reason)
    for item in items:
        if "requires_working_pybkt" in item.keywords:
            item.add_marker(skip)
