# Knowledge Dependency Analyzer

> When a student fails a topic, the cause is often not that topic. This system walks
> backward through a directed acyclic graph of prerequisite knowledge components, uses
> Bayesian Knowledge Tracing to decide mastery at each ancestor, and halts at the earliest
> concept the student has not mastered — the actual gap. Confirmed masteries are written
> into a persistent per-student Concept Bank that seeds future priors.

Final year project, Rwanda Polytechnic, Musanze College.

**Status: Phase 0 of 10 — repository foundation.** No diagnostic behaviour exists yet, and
no results have been measured. This README describes what is built as it is built; sections
below marked *not yet built* are placeholders for the phase that will fill them.

## The problem

Remediation in most adaptive systems operates at the level of the failed item. A student
who cannot solve a quadratic equation is given more quadratic equations. If the true deficit
is several levels below — integer arithmetic, or the distributive property — that practice
is wasted, and the student's experience is of repeated failure at a topic they were never
equipped to attempt.

Locating the real gap is a search problem over a prerequisite structure. This project treats
it as one: represent prerequisites as a DAG, estimate mastery per node from response data,
and search backward from the observed failure to the earliest unmastered ancestor.

The system is built to be interpretable. Every halt decision is a posterior estimate against
a stated threshold, and every traversal is logged, so a teacher can be shown why a
particular concept was named as the gap. That is the reason for choosing Bayesian Knowledge
Tracing over a deep knowledge tracing model whose predictions cannot be explained to the
teacher who has to act on them.

## System overview

*Not yet built.* Architecture and request-lifecycle diagrams arrive with the HTTP API in
Phase 6.

The intended shape:

```
Junyi dataset ──► ingestion ──► prerequisite DAG (Postgres edges, NetworkX in memory)
                                        │
response data ──► BKT fitting ──► per-component mastery posteriors
                                        │
     failed component ──► backward tracer ──► earliest unmastered ancestor
                                        │
                              diagnostic probes ──► Concept Bank
```

## Getting started

### Prerequisites

- **Linux, on Python 3.11.** Both constraints are correctness requirements. `pyBKT` ships
  its compiled expectation step as manylinux wheels for cp36 through cp311 only; every other
  combination falls back to a pure-Python implementation whose EM step never runs, so every
  fit returns NaN without raising. Linux alone is not enough — Python 3.12 resolves to the
  broken wheel too. On Windows, use WSL2. `uv` installs the correct interpreter from
  `requires-python`. See [ADR-0003](docs/adr/ADR-0003-linux-runtime-for-pybkt.md) for the
  full analysis.
- [uv](https://docs.astral.sh/uv/) for Python dependency management.
- Docker, for PostgreSQL.

### Setup

The working copy lives **inside the WSL filesystem**, not under `/mnt/c`. Keeping it on the
Windows mount makes `mypy` roughly twenty times slower and `uv sync` around fifty times
slower; the measurements are in
[ADR-0004](docs/adr/ADR-0004-development-environment.md). Clone it from a WSL shell:

```bash
cd ~
git clone https://github.com/princeAlan25/knowledge-dependency-analyzer.git
cd knowledge-dependency-analyzer

cp backend/.env.example backend/.env
uv sync --project backend
uv run --project backend pre-commit install

docker compose up -d postgres
uv run --project backend alembic upgrade head
```

Edit it from Windows by opening that directory through VS Code's Remote-WSL extension, which
runs the editor's language server inside Linux against the same interpreter the tests use.
Opening the folder over the `\\wsl$` network path instead gives Windows tooling a Linux
checkout and reintroduces the performance problem above.

Run git from the WSL shell too, so the pre-commit hooks fire.

### Verify the installation

```bash
cd backend
uv run python -c "from kda.features.mastery import verify_mastery_backend; print(verify_mastery_backend())"
```

This prints `MasteryBackend.COMPILED` on a correct installation and raises
`BrokenMasteryBackendError` otherwise. Run it before trusting any result the system
produces.

### Quality gate

Every branch must pass all four before it is merged:

```bash
cd backend
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src/
uv run pytest
```

## Architecture

The backend is organised by capability rather than by technical role. Each feature slice in
`backend/src/kda/features/` owns its router, service, algorithm, repository, schemas,
errors, and tests in a single directory, so a capability can be read, tested, or removed as
a unit.

```
backend/src/kda/
  features/        one directory per capability
  platform/        configuration, database session, logging
  domain/          value objects shared across slices
  api/             composition root; wires feature routers only
```

Import rules: a slice may import from `domain/`, `platform/`, and its own internals, and
nothing else. Cross-slice access goes through the target slice's `__init__.py`. No slice
imports another slice's repository or router. A type needed by two slices is promoted to
`domain/`.

The reasoning, and the layer-first layout that was rejected, are recorded in
[ADR-0001](docs/adr/ADR-0001-feature-sliced-architecture.md).

### Decisions

| ADR | Decision |
|---|---|
| [0001](docs/adr/ADR-0001-feature-sliced-architecture.md) | Feature slices over technical layers |
| [0002](docs/adr/ADR-0002-python-fastapi-single-process.md) | One Python process for API and mastery engine, rather than a Nest API with a Python sidecar |
| [0003](docs/adr/ADR-0003-linux-runtime-for-pybkt.md) | Linux runtime, and a startup guard that refuses a broken pyBKT build |
| [0004](docs/adr/ADR-0004-development-environment.md) | Working copy inside the WSL filesystem, edited over Remote-WSL |

## Features

### Mastery backend verification

**What it does.** Detects which `pyBKT` implementation is installed and refuses to run on
one that cannot produce valid estimates.

**Why it exists.** `pyBKT` publishes two implementations of the EM expectation step: a
compiled one (Eigen and OpenMP) distributed as manylinux wheels for cp36 through cp311, and
a pure-Python fallback in the `py3-none-any` wheel. The fallback wraps its entire parallel
dispatch in `if __name__ == "__main__":`, which is never true for an imported module. The
loop that accumulates softcounts therefore never executes, every softcount remains zero, and
the prior is computed as `0 / 0`. A fit on 200 simulated students with known parameters
returned `prior=NaN`, `learns=1.0`, `guesses=slips=0.5`, and raised nothing.

Which implementation you get depends on the interpreter as well as the platform, which is
easy to get wrong: this project was initially pinned to Python 3.12 and resolved to the
broken wheel on Linux until the guard below caught it.

**How it works.** `detect_mastery_backend()` checks whether the compiled `pyBKT.fit.E_step`
module is importable, which is what distinguishes the two distributions.
`verify_mastery_backend()` raises `BrokenMasteryBackendError` when only the fallback is
present, carrying the remediation in the message. A separate
`MasteryBackendUnavailableError` distinguishes "pyBKT is not installed" from "pyBKT is
installed but broken".

Detection is structural and therefore cheap enough for startup. It is backed by a
behavioural test: `test_parameter_recovery.py` simulates 500 learners over 30 opportunities
from known parameters and asserts the estimator recovers them, that no parameter sits at a
bound, that predictions contain no missing values, and that AUC beats chance. Those tests
carry the `requires_working_pybkt` marker and skip where the compiled build is absent, so
CI asserts the compiled backend is installed before running the suite — otherwise a skip
would read as a pass.

**Public interface.** `kda.features.mastery` exports `MasteryBackend`,
`detect_mastery_backend`, `verify_mastery_backend`, and the three error types.

**Limitations.** Detection infers correctness from the presence of the compiled module
rather than from behaviour. If upstream fixes the pure-Python EM, this guard will still
reject it and the check will need revisiting.

**How to verify it.**

```bash
cd backend && uv run pytest src/kda/features/mastery -v
```

### Everything else

*Not yet built.* Phases 1 through 10 add Junyi ingestion and the prerequisite DAG, the BKT
engine, the backward tracer, diagnostic probes, the Concept Bank, the HTTP API, the
frontend, and the Rwandan CBC curriculum bootstrapping. Each gets a section here as it
lands.

## Evaluation

*Not yet measured.* No number will appear in this section that was not produced by a script
in `evaluation/` and recorded in `evaluation/results/` together with its commit SHA, random
seed, dataset version, and preprocessing configuration.

Three studies are planned for Phase 9: predictive accuracy (AUC and RMSE under five-fold
cross-validation on Junyi), gap-localisation accuracy (simulated students with an injected
known missing prerequisite), and a usability instrument.

## Data and privacy

*Not yet written.* The dataset licensing position and the posture under Rwanda's Law No.
058/2021 relating to the protection of personal data and privacy — consent, minimisation,
pseudonymisation, retention, and the data protection officer role — are documented in
Phase 10.

Datasets are not committed to this repository. `data/` is ignored by git; ingestion scripts
fetch and checksum their inputs.

## Limitations and future work

*Not yet written.* Written honestly in Phase 10, once there are results to be honest about.

## References

- Corbett, A. T., & Anderson, J. R. (1994). Knowledge tracing: Modeling the acquisition of
  procedural knowledge. *User Modeling and User-Adapted Interaction*, 4(4), 253–278.
- Badrinath, A., Wang, F., & Pardos, Z. (2021). pyBKT: An accessible Python library of
  Bayesian Knowledge Tracing models. *Proceedings of the 14th International Conference on
  Educational Data Mining*.
- Chang, H.-S., Hsu, H.-J., & Chen, K.-T. (2015). Modeling exercise relationships in
  e-learning: A unified approach. *Proceedings of the 8th International Conference on
  Educational Data Mining*. (Junyi Academy dataset.)

## Licence

MIT. See [LICENSE](LICENSE).
