# Project State

**Last updated:** 2026-07-28  **Commit:** 7b700a0 (`main` is 8303b4f)  **Days to feature freeze (Aug 27):** 30  **Days to deadline (Aug 31):** 34

## Phase

Phase 0 of 10 — repository foundation. Started four days ahead of the Aug 1 build window.

## Complete

- [x] Nothing merged to `main` yet. `main` holds the initial commit only.

## In flight

Branch: `chore/repo-foundation`
Goal: Phase 0 — toolchain, quality gate, database, CI, charter, ADRs, README skeleton.

Done so far:
- `uv` installed on both hosts; Python pinned via `requires-python` in `backend/pyproject.toml`
- `backend/pyproject.toml` with exact-pinned runtime and dev dependencies; ruff, mypy strict, pytest, hypothesis, coverage configured
- `CLAUDE.md` committed to the repository, so a fresh session has a contract to read
- `.gitignore` extended for Python, virtualenvs, tool caches, and `data/`
- `kda.platform.config.Settings` (pydantic-settings, `KDA_` prefix, `extra="forbid"`) and `kda.platform.database` (declarative `Base`, engine, session scope)
- `kda.features.mastery` — backend detection, `verify_mastery_backend()`, three domain errors, 5 unit tests
- `test_parameter_recovery.py` — behavioural regression test for the estimator, marked `requires_working_pybkt`
- `docker-compose.yml` — Postgres 16 on host port 5433
- Alembic initialised; `env.py` takes its URL from `Settings` rather than `alembic.ini`; no migrations yet (no models yet)
- `.pre-commit-config.yaml`; `.github/workflows/ci.yml`
- ADR-0001, ADR-0002, ADR-0003
- README rewritten to the charter section 9 structure, honest about what does not exist

- Python pinned to 3.11 so the compiled `pyBKT` wheel resolves; ADR-0003 corrected and the
  README's prerequisites rewritten to match

Remaining before handoff: nothing. The gate passes in full.

Committed as `60fc346` and pushed on 2026-07-28 after Prince tested and authorised it. He
opened and merged PR #1, so `main` is now `8303b4f`.

A follow-up commit `7b700a0` fixes the pre-commit `mypy` hook (see below). It is pushed to
`chore/repo-foundation` but landed after PR #1 merged, so **`main` does not have it yet** and
still carries the broken hook. It needs a second pull request.

Awaiting: Prince to merge `7b700a0` into `main`.

## Working tree loss and restoration, 2026-07-28

The working tree was reduced to the initial commit at some point before this session:
`backend/`, `docs/`, `PROJECT_STATE.md`, `CLAUDE.md`, `docker-compose.yml`,
`.pre-commit-config.yaml` and `.github/workflows/ci.yml` were gone, and `.gitignore` and
`README.md` had reverted to their pre-Phase-0 contents. An untracked `recover.py` was
present and then also disappeared. `.github/workflows/` survived as an empty directory.
No commit, stash or reflog entry records the deletion, so the cause is not recoverable
from git; the surviving evidence is consistent with an untracked-file deletion rather
than any git operation.

Phase 0 had been `git add`ed but never committed, so all 27 blobs survived as unreachable
objects. Every file was restored from `git cat-file` and verified byte-identical by
re-hashing with `git hash-object`. Nothing was reconstructed by hand or from memory.

One path was inferred rather than recovered: git stores no filenames for unreachable
blobs, so `conftest.py` was placed at `backend/conftest.py`. It is loaded there and the
skip logic works, but if it previously sat elsewhere the location is worth a glance.

Lesson applied going forward: commit at the end of a working session rather than leaving
a phase staged-but-uncommitted. Unreachable objects are only safe until `git gc` runs.

## Verified on 2026-07-28 (WSL2 and Docker now available)

WSL2 (Ubuntu 24.04.4, kernel 6.18.33.2) and Docker Desktop (server 29.6.2) are installed,
which cleared most of the previous blockers. Confirmed by running, not by assumption:

Final state, all on Python 3.11.15 under WSL2:

- `verify_mastery_backend()` — returns `MasteryBackend.COMPILED`
- `ruff check .` — clean
- `ruff format --check .` — 13 files already formatted
- `mypy --strict src/` — no issues in 11 source files
- `pytest` — **10 passed, 0 skipped**; the five `requires_working_pybkt` parameter-recovery
  tests execute for the first time rather than skipping
- `uv sync --frozen` — lockfile agrees with `pyproject.toml`
- `docker compose up -d postgres` — container healthy, Postgres 16.14
- Postgres reachable from WSL on `localhost:5433`
- `alembic upgrade head` — connects through `Settings` and succeeds against the empty
  migration set
- `pre-commit run --all-files` — hook environments install and execute

Re-run after the commit, once the files were tracked and the hooks could actually see them,
this surfaced two defects that the earlier empty run had masked:

- `backend/alembic/README` had no trailing newline; `end-of-file-fixer` corrected it.
- **The `mypy` pre-commit hook was misconfigured and would have failed every commit.** It
  ran `uv run --project backend mypy --strict backend/src/` from the repository root. mypy
  discovers its configuration from the working directory, and the root has no
  `pyproject.toml`, so the entire `[tool.mypy]` block was silently ignored — including the
  `pyBKT` import override, `mypy_path`, and `packages`. The hook reported an
  `import-untyped` error that the real gate does not. It now runs from `backend/`, which
  mirrors the CI step exactly. All hooks pass.

The lesson generalises: a hook that has never run against real files has not been tested.

One caveat remains, stated so it is not mistaken for a stronger result than it is:

- `alembic upgrade head` succeeded against zero migrations. It proves the connection and
  the `Settings` wiring, not that any migration applies.

## CI, verified 2026-07-28

The workflow executed for the first time on PR #1 and again on the merge to `main`. Both
runs succeeded (run IDs 30384142305 and 30384218493, 43s each) on `ubuntu-24.04`:

```
uv sync --frozen    Downloading cpython-3.11.15-linux-x86_64-gnu
                    Installed 66 packages in 143ms
Assert backend      MasteryBackend.COMPILED
ruff check          All checks passed!
ruff format         13 files already formatted
mypy --strict       Success: no issues found in 11 source files
pytest              10 passed in 3.62s
```

This is the independent confirmation the local runs could not give. `uv` resolved and
downloaded 3.11.15 from `requires-python` with no interpreter setup step, the compiled
`pyBKT` wheel was selected on a clean machine, and the parameter-recovery tests executed
rather than skipping. The ADR-0003 remedy holds outside this laptop.

## ADR-0003 was factually wrong; corrected 2026-07-28

ADR-0003 stated that `pyBKT` publishes compiled manylinux wheels and that moving to Linux
therefore resolves the silent-NaN defect. Moving to Linux is not sufficient.

Measured from the PyPI JSON API: `pyBKT` 1.4.1 publishes compiled manylinux wheels for
**cp36 through cp311 only**. There is no cp312 wheel. `pyBKT` 1.4.2 publishes an sdist and
nothing else.

Because `requires-python` pins 3.12, `uv sync` on Linux resolves to the pure-Python
`py3-none-any` wheel — the broken one. Confirmed on the installed environment: the
`dist-info` reads `Root-Is-Purelib: true`, `Tag: py3-none-any`, and there is no
`E_step*.so` anywhere in the package. `verify_mastery_backend()` correctly raised
`BrokenMasteryBackendError` on Linux, which is the guard doing its job.

The guard and the parameter-recovery test are vindicated by this: the wrong interpreter
version produced exactly the silent failure they were written to catch.

Remedy applied: `requires-python` is now `==3.11.*`, with `ruff.target-version` and
`mypy.python_version` moved to match, the lockfile regenerated, and the CI comment
rewritten. Verified on the real project environment, not a throwaway:

- `uv` installs `pyBKT-1.4.1-cp311-cp311-manylinux_2_17_x86_64.whl`
  (`Root-Is-Purelib: false`), containing `E_step.cpython-311-x86_64-linux-gnu.so`
- Fitting 500 simulated learners over 30 opportunities from known parameters
  (`prior=0.20, learns=0.15, slips=0.10, guesses=0.20`, seed 20260801) recovered
  `prior=0.1884, learns=0.1599, slips=0.1005, guesses=0.2011` — every parameter within
  0.012 of truth, zero NaN predictions, AUC 0.7669 on the synthetic data

This is a toolchain check on simulated data, not an evaluation result. No Junyi number has
been produced and `evaluation/` does not exist yet; it arrives with Phase 9.

## Decisions taken

- **Feature-sliced backend, not layer-first** — ADR-0001
- **One Python process for API and mastery engine**, rather than a Nest API with a Python ML sidecar — ADR-0002
- **Backend runs on Linux, on Python 3.11**, with a startup guard that refuses a pure-Python `pyBKT` build, plus a parameter-recovery test — ADR-0003. The interpreter pin is a correctness requirement: compiled `pyBKT` wheels stop at cp311. Decided with Prince on 2026-07-28 after a Linux install on 3.12 still resolved to the broken wheel. Building the sdist on 3.12 was considered and rejected — it needs a C++ toolchain everywhere and swaps a published artifact for a locally compiled one.
- **Junyi release: the 2015 Chang et al. dataset**, not the 2020 Online Learning Activity dataset. Decided with Prince on 2026-07-28. It ships an explicit exercise-relationship file, so the prerequisite DAG comes largely from the data rather than from derivation, which is the right risk profile for a one-month build. Phase 1 ingests this release.
- **`scikit-learn` pinned below 1.8.** 1.9.0 makes `pyBKT` unimportable: `pyBKT/util/metrics.py` probes sklearn metrics with plain Python lists at import time and `log_loss` now requires a `.dtype`. 1.5.2, 1.6.1, 1.7.2 verified to import.
- **`numpy` pinned to 1.26.4.** The pyBKT manylinux wheels date from 2023 and were built against the NumPy 1.x ABI. Now partially validated: 1.26.4 works against the cp311 compiled wheel.
- **mypy runs `--strict` but without `disallow_any_explicit` and `disallow_any_unimported`.** Both are beyond `--strict` and fight libraries that ship no stubs rather than catching real defects. The charter requires `mypy --strict`, which is met exactly.
- **Postgres on host port 5433**, so a locally installed Postgres does not conflict.

## Open questions for Prince

1. **Does a Junyi copy already exist locally, or should Phase 1 fetch it?** The release is
   settled (2015 Chang et al.); only the source is open. Ingestion will checksum whatever it
   is given either way.
2. **Where should the development workflow live?** The split between a Windows editor and a
   Linux runtime works but needs `UV_PROJECT_ENVIRONMENT` set by hand. See the debt entry
   below; opening the folder through VS Code's Remote-WSL extension would remove the split.

## Known issues / debt

- `pyBKT` 1.4.2 cannot be installed by `uv`: its sdist metadata declares version 1.4.1 while the filename claims 1.4.2, and it publishes no wheels at all. Pinned to 1.4.1.
- The Linux virtualenv lives at `~/.venvs/kda` rather than `backend/.venv`, so a Windows venv and a WSL venv cannot overwrite each other at the same path and the environment stays off the slow `/mnt/c` mount. It has to be selected with `UV_PROJECT_ENVIRONMENT`, which the pre-commit `mypy` hook does not set. Settle this together with the interpreter question; running the whole workflow inside WSL through VS Code's Remote-WSL extension would remove the split entirely.
- `docker-credential-desktop.exe` is not on PATH. Docker Desktop was installed through WinGet, which links only `docker.exe` and `dockerd.exe`, so `docker compose pull` fails with a credentials error until `%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin` is prepended. Adding it to the user PATH permanently is a machine change, left for Prince.
- CI pins `uv` 0.11.32; the WSL host has 0.11.33 and the Windows host 0.11.32. Harmless for a `--frozen` sync, but worth keeping aligned.
- CI does not yet start Postgres. Add the service when Phase 1 introduces the first test that needs a database.
- The workflow's triggers are `push` to `main` and `pull_request`, so pushing a feature branch fires neither. CI first runs when the pull request is opened. Worth knowing before assuming a branch push has been checked.
- The interpreter is pinned to the 3.11 series, not to an exact patch. `uv` resolved 3.11.15 here. Add a `.python-version` if patch-level drift between machines ever matters for a result.
- Slice import boundaries from ADR-0001 are conventions checked by review. If they start slipping, add `import-linter`. Not worth the setup cost with one slice.

## Next 3 actions

1. Merge `7b700a0` into `main` so the pre-commit `mypy` hook is fixed there too.
2. Run `pre-commit install` on any machine that will commit, so the hooks actually fire.
   They are configured and passing but are not installed into `.git/hooks`, so nothing runs
   them automatically today.
3. Open `feature/junyi-ingestion` for Phase 1 against the 2015 Chang et al. release.
