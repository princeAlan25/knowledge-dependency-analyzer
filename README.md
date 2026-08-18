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

### Data

Two Junyi files are needed, and neither is committed — `data/` is git-ignored, and the
ingestion paths checksum whatever they are given.

**The exercise table** builds the prerequisite DAG. Download the 2015 Chang et al. dataset
(PSLC DataShop, dataset 1198) and point the ingestion CLI at `junyi_Exercise_table.csv`; see
the knowledge-graph feature section below.

**The problem log** feeds the mastery engine. It is 2.49 GB across 25,925,992 rows, which
does not fit on this machine, so it is reduced off-machine once to the five columns BKT reads
and downloaded as Parquet — roughly a twentieth of the size. The procedure is
[docs/runbooks/reduce-problem-log.md](docs/runbooks/reduce-problem-log.md) and the reasoning
is [ADR-0006](docs/adr/ADR-0006-problem-log-reduction.md). Put the resulting
`junyi_problem_log.parquet` and its `.report.json` in `backend/data/raw/`.

The report artifact records the SHA-256 of both the source and the output, the row and
cardinality counts, and the commit that produced them. Keep it: it is what ties a later
result to an exact input.

### Verify the installation

```bash
cd backend
uv run python -c "from kda.features.mastery import verify_mastery_backend; print(verify_mastery_backend())"
```

This prints `MasteryBackend.COMPILED` on a correct installation and raises
`BrokenMasteryBackendError` otherwise. Run it before trusting any result the system
produces.

### Quality gate

Every branch must pass all of these before it is merged:

```bash
cd backend
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src/
uv run lint-imports
uv run pytest

# The evaluation scripts are held to the same standard as the code they exercise.
# They sit outside backend/, so the root ruff.toml is what makes both resolve to
# one configuration.
cd .. && uv run --project backend ruff check . && uv run --project backend ruff format --check .
```

`lint-imports` checks the slice boundary rules from ADR-0001 — that no slice reaches into
another's router or repository, and that nothing below a composition root imports one. These
were conventions checked by review until the API was found reaching into `knowledge_graph`'s
ORM models and both routers into `kda.api`.

The frontend has its own gate:

```bash
cd frontend
npm ci
npm run lint        # eslint, including the layer-direction rules
npm run typecheck   # tsc --strict, with noUncheckedIndexedAccess
npm test            # vitest
npm run build
```

Node 22 is required and pinned in `frontend/.nvmrc`.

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
| [0005](docs/adr/ADR-0005-junyi-preprocessing.md) | Junyi preprocessing: edge direction, natural key, and failing loudly on unresolvable prerequisites |
| [0006](docs/adr/ADR-0006-problem-log-reduction.md) | Reduce the problem log off-machine; keep pyBKT and every reported number local |
| [0007](docs/adr/ADR-0007-halt-condition-and-mastery-threshold.md) | The gap is an unmastered component whose prerequisites are mastered; threshold 0.95 |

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

### Junyi ingestion and the prerequisite DAG

**What it does.** Reads the Junyi Academy exercise table, turns its `prerequisites` column
into an edge list, validates the result as a directed acyclic graph, reports its structure,
and persists it as the knowledge graph the rest of the system traverses.

**Why the DAG comes first.** Backward tracing is a search over this structure. If the graph
is wrong the gap it names is wrong, and no amount of care in the mastery engine recovers
that. The graph is therefore validated at construction rather than trusted at traversal.

**How it works.**

1. `read_exercise_table` parses the CSV with `csv.DictReader`, requiring the `name` and
   `prerequisites` columns and rejecting the file outright if either is absent. The file is
   read as `utf-8-sig`, because the published table carries a byte-order mark that would
   otherwise become part of the first column name.
2. Each row yields a `JunyiExercise`. The exercise name is the identifier — see the natural
   key decision below. Empty prerequisite fields, and the literals `null`, `none` and `nan`,
   are treated as "no prerequisite" rather than as an exercise called `null`.
3. `PrerequisiteGraph` builds a `networkx.DiGraph` with edges directed **from prerequisite
   to dependent**, so a component's `ancestors` are exactly the knowledge it presupposes and
   backward tracing is an ancestor walk. Nodes and edges are inserted in sorted order, so
   iteration is deterministic across runs.
4. Construction fails on a cycle with `CyclicPrerequisiteError`, which carries the offending
   cycle, and on an edge naming an exercise absent from the table with
   `UnknownPrerequisiteError`. An invalid graph therefore cannot exist as an object.
5. `ingest_exercise_table` parses and validates fully before touching the database, then
   replaces the stored graph in one transaction and returns the SHA-256 of the source file.

**Design decisions.** Recorded in
[ADR-0005](docs/adr/ADR-0005-junyi-preprocessing.md): edge direction, the exercise name as
the natural key, splitting the prerequisite field on commas and failing loudly on anything
unresolvable, and replace-rather-merge ingestion.

**Data model.**

| Table | Columns | Notes |
|---|---|---|
| `knowledge_component` | `id` (PK, the exercise name), `topic`, `area` | One row per exercise |
| `prerequisite_edge` | `id`, `prerequisite_id` → FK, `dependent_id` → FK | Unique on the pair; both sides indexed and `ON DELETE CASCADE` |

**Public interface.** `kda.features.knowledge_graph` exports `PrerequisiteGraph`,
`PrerequisiteEdge`, `GraphStatistics`, `ExerciseTable`, `JunyiExercise`,
`read_exercise_table`, `build_graph`, `ingest_exercise_table`, `IngestionReport`, and the
five domain errors.

**The ingested graph.** Measured on 2026-07-29 from `junyi_Exercise_table.csv`, SHA-256
`13292cc2c809985abbacedaba434e39aeb02a7fcb2a32f17b60c4d3f4d769546`, reproducible with the
`--dry-run` command below.

| | |
|---|---|
| Rows in the exercise table | 837 |
| Knowledge components | 835 (two exercises appear twice, identically) |
| Prerequisite edges declared | 981 |
| Edges excluded in preprocessing | 3 |
| Edges in the graph | 978 |
| Roots (no prerequisite) | 98 |
| Leaves (nothing depends on them) | 292 |
| Isolated (neither) | 59 |
| Longest prerequisite chain | 65 edges |

Components by area: arithmetic 301, algebra 257, geometry 161, probability-statistics 40,
analytic-geometry 30, biology 12, calculus 10, unlabelled 19.

**Every prerequisite name resolved.** All 981 declared prerequisites matched a row in the
table, which confirms the comma-separator reading of the field: had it been wrong, fragments
would have failed to resolve and ingestion would have stopped.

The longest chain runs from `count_one_by_one_1` to `chain_rule_1` — sixty-five steps from
counting objects one by one to the calculus chain rule. `solving_quadratics_by_factoring`
has 139 ancestors. Both numbers are the argument for this project: a student who fails
quadratic factorisation has 139 candidate gaps behind them, and no teacher is going to probe
139 concepts. Locating the earliest unmastered one is a search problem, which is what the
backward tracer in Phase 3 exists to solve.

**Preprocessing applied.** Three of the 981 declared edges are excluded, each listed
individually in `preprocessing.py` with its justification, and each logged at ingestion:

| Excluded edge | Reason |
|---|---|
| `number_sense_length_l1` → itself | An exercise cannot be its own prerequisite |
| `proportions_1` → itself | As above |
| `simplifying_radicals` → `adding_and_subtracting_radicals` | Closes a three-cycle; `relationship_annotation_training.csv` scores the opposite direction 7.56/9 across nine annotators |

The published relation is therefore **not** acyclic as distributed: it contains two
self-loops and one three-cycle among `simplifying_radicals`,
`adding_and_subtracting_radicals` and `radical_multiplication_and_division`. The exclusions
are enumerated rather than produced by a cycle-breaking heuristic, because a heuristic
removes whichever edge it reaches first and its result can change with iteration order — the
graph every downstream number rests on has to be reproducible. After the exclusions the
graph is validated acyclic in the ordinary way, so a future dataset that introduced a new
cycle would still be rejected.

**Assumptions and limitations.**

- The prerequisite field is split on commas. Any fragment that does not resolve to a row
  raises rather than being dropped, so a wrong reading fails loudly instead of silently
  producing a truncated DAG. On the published table nothing failed to resolve.
- Two exercises (`matrix_mul_two`, `matrix_app_fruit_oil`) appear twice, identical except
  for `creation_date`. Identical repeats are collapsed; a repeat that disagreed on
  prerequisites, topic or area would raise, since there would be no non-arbitrary way to
  choose between the rows.
- The direction chosen for the radicals cycle rests on a single annotated pair rated by nine
  people. It is the best evidence available in the dataset, but it is one judgement, not a
  consensus of many.
- Exercises are not filtered by the `live` column; retired exercises remain components so
  that historical attempts referencing them keep their edges.
- The relationship annotation file is used only to justify that one exclusion. The DAG comes
  from the exercise table, as the build plan specifies.
- These are structural statistics of the dataset, not evaluation results. No model has been
  fitted and no predictive metric has been measured; that is Phase 2 and Phase 9.

**How to verify it.**

```bash
cd backend
uv run pytest src/kda/features/knowledge_graph -v

docker compose up -d postgres            # from the repository root
uv run alembic upgrade head
uv run python -m kda.features.knowledge_graph.cli path/to/junyi_Exercise_table.csv --dry-run
uv run python -m kda.features.knowledge_graph.cli path/to/junyi_Exercise_table.csv
```

The dry run parses, validates and reports without writing. A cyclic or inconsistent table
exits non-zero and names the offending components, and nothing is persisted.

**References.** Chang, Hsu & Chen (2015), which published the dataset and its annotations;
see the reference list below.

### Mastery estimation

**What it does.** Fits Bayesian Knowledge Tracing parameters for each knowledge component
from the Junyi attempt log, and applies them to a learner's responses to produce a posterior
probability that the learner has mastered that component.

**How it works.** BKT models a learner as being in one of two latent states — mastered or
not — and four parameters describe the rest: `prior` P(L₀), the chance of arriving already
mastered; `learns` P(T), the chance of acquiring mastery at each opportunity; `guesses` P(G),
the chance of answering correctly without mastery; and `slips` P(S), the chance of answering
incorrectly despite it.

Each response updates the posterior in two steps. First Bayes' rule conditions on what was
observed:

```
correct:    P(L|obs) = L(1-S) / [ L(1-S) + (1-L)G ]
incorrect:  P(L|obs) = L·S    / [ L·S    + (1-L)(1-G) ]
```

then the learning transition allows for having acquired mastery since:

```
P(L') = P(L|obs) + (1 - P(L|obs))·T
```

`pyBKT` fits the four parameters; the update above is implemented in this repository rather
than delegated. That is deliberate. It is a closed form, and keeping it separate means the
backward tracer can carry a posterior forward probe by probe without holding a fitted model,
and the invariants can be property-tested without fitting anything.

**Two refusals.** A BKT fit on thin data returns four numbers that look exactly like a good
fit, so the estimator declines rather than producing them.

`InsufficientOpportunitiesError` is raised before fitting, when too few learners have long
enough sequences for the parameters to be identifiable. The floor counts **learners who
reach the sequence length**, not the mean sequence length — most learners attempt a component
a handful of times and stop, so a mean-based floor rejects even the busiest components in the
dataset. `addition_1` has 73,554 learners at a mean of 12.2 attempts, of whom 11,253 have
fifteen or more.

`DegenerateFitError` is raised after fitting, when guess + slip ≥ 1. Past that bound the
model inverts: an unmastered guesser is likelier to answer correctly than a master is, so the
posterior moves away from the truth and "mastery" stops meaning mastery. Baker, Corbett and
Aleven (2008) call this model degeneracy.

`Probability` is a value object that refuses NaN and anything outside [0, 1], because BKT's
characteristic failure is a NaN prior that looks like a number all the way to the report.

**Coverage of the graph.** Measured on the published log: 722 of the 835 graph components
appear at all, and **527 clear the data floor**. The remaining 308 cannot carry a fitted
estimate — 113 have no attempt data and 195 too little. What the backward tracer does when it
reaches one of those is an open design question, recorded in `PROJECT_STATE.md`.

**Public interface.** `kda.features.mastery` exports `MasteryEstimator`, `FittedParameters`,
`fit_component`, `BktParameters`, `AttemptLog`, the posterior functions `observe`, `trace`
and `probability_correct`, and the error types.

**Assumptions and limitations.**

- One parameter set per component, shared across learners. Individualised priors arrive with
  the Concept Bank in Phase 5.
- Components near the ceiling are weakly identified. `addition_1` fits a guess of 0.58
  because with a prior of 0.98 almost no unmastered behaviour remains for that parameter to
  be estimated from. This is a known property of BKT, not a defect, and it is why the
  degeneracy check exists.
- Ordering uses `time_done`, with `problem_number` as a tiebreak.
- 308 components cannot be fitted at all.

**How to verify it.**

```bash
cd backend
uv run pytest src/kda/features/mastery -v
```

**References.** Corbett & Anderson (1994) for the model; Baker, Corbett & Aleven (2008) for
model degeneracy; Badrinath, Wang & Pardos (2021) for `pyBKT`. See the reference list below.

### Backward tracing

**What it does.** Takes a component a learner has failed and walks backward through its
prerequisites to the earliest component the learner has not mastered but is equipped to learn.
That component is the thing to teach.

**The halt condition, and the two wrong answers it avoids.** The gap is not the first
unmastered ancestor: the learner may not have mastered that one precisely because something
beneath it is missing, so reteaching it builds on a hole. Nor is it the deepest unmastered
ancestor: that sends a secondary-school learner back to counting objects because a posterior
dipped. The useful stop is a component that is **unmastered and whose every direct
prerequisite is mastered** — the earliest point at which teaching can succeed. A component
with no prerequisites qualifies trivially, which is correct.

```
def _walk(component):
    if mastered(component):
        return None
    for prerequisite in sorted(direct_prerequisites(component)):
        earlier = _walk(prerequisite)
        if earlier is not None:
            return earlier
    return component
```

**Why the traversal is safe.** The graph is validated acyclic at construction, so the walk
terminates. Prerequisites are iterated in sorted order, because without it two runs on
identical data could name different components when several branches qualify, and a diagnostic
that is not reproducible is not defensible. A component reachable by several paths is assessed
once: re-assessment could not change the verdict, and this graph has enough diamond structure
that re-walking would be exponential. That memoisation is safe because an unmastered
assessment always ends the walk, so a component reached twice was necessarily found mastered.
`TraceDepthExceededError` bounds a runaway walk; on a validated DAG it should be unreachable,
so reaching it means the graph did not come through `PrerequisiteGraph`.

**Every halt explains itself.** A trace carries each visited component, its posterior, whether
that posterior came from a fitted or a pooled parameter set, the verdict against a stated
threshold, and — since ADR-0008 — how much the evidence at that component was worth:

```
student 131169 failed multiplying_fractions
threshold 0.9500, visited 2 component(s)
multiplying_fractions p=0.6867 [fitted, WEAK d=0.4817] NOT mastered
  multiplying_fractions_0.5 p=0.9665 [fitted, WEAK d=0.4288] mastered
earliest unmastered prerequisite: multiplying_fractions
caution: 2 of 2 verdict(s) rest on parameters whose guess and slip rates leave them
         barely able to tell mastery from guessing
```

**Discriminability.** `d = (1 − slip) − guess` is the difference between how often a master
and a non-master answer correctly — what one probe is actually worth. It reaches 0 exactly
when the fit becomes degenerate, so it and `is_degenerate` are two readings of the same
quantity. Study 2 found this, not the traversal, to be what bounds the system: a component
fitted with a guess rate near 0.44 cannot be shown unmastered by any number of probes. The
tracer therefore reports it on every step and flags verdicts below 0.6 — the edge of the
guess ≤ 0.30, slip ≤ 0.10 region the BKT literature treats as interpretable. **The walk is
unchanged by the flag.** Reporting confidence is not the same as acting on it, and altering
the halt condition would have invalidated everything already measured. See ADR-0008.

**Interface.** `BackwardTracer(graph, mastery, threshold, depth_limit, weak_discriminability)`
with `trace(student_id, failed_component) -> TraceResult`. `mastery` is a `MasteryProvider`
protocol, which is what lets the same tracer run against stored posteriors, live probes, or a
stub, with no knowledge of which.

**Limitations.** One gap per trace, though a learner may have several. The threshold is a
single global constant rather than per-component. Depth-first ordering means that when two
branches both qualify, the alphabetically earlier one wins — reproducible, but arbitrary.

### Diagnostic probes

**What it does.** Rather than trusting a stored posterior, asks the learner. At each component
the walk visits, probes are served until the posterior clears the threshold, the allowance
runs out, or the session budget is spent.

**How it plugs in without touching the tracer.** `ProbingMasteryProvider` satisfies the same
`MasteryProvider` protocol the tracer already depends on. When the tracer asks for mastery at
a component, this asks the learner instead of reading a prior. Selection stays behind the
protocol and the traversal stays ignorant of it, which is what keeps the two testable apart.

**What a probe is.** The Junyi release ships attempt logs but no item bank — no question text,
no answer keys — so a probe replays a real held-out attempt rather than inventing one. Every
response fed into a posterior is an outcome a real learner actually produced, which is what
keeps study 2 reproducible from the dataset alone. Authored items for the CBC sub-domain
arrive in Phase 8 behind the same `ProbeSource` protocol.

**Adaptivity.** Probing stops as soon as the verdict is clear: the walk only needs to know
which side of the threshold a component falls on, and asking again spends the learner's
patience for nothing. A component that clears early costs fewer questions.

**The budget is not a soft limit.** Phase 4 established, and study 2 quantified, that the
session budget changes the diagnosis rather than degrading it. Components the budget cannot
reach sit at their population priors, nearly all of which are below the threshold, so they
read as unmastered and the walk runs on to a root. At a budget of 5, off-path errors dominate
at 130 of 200 traces; at 160 they fall to 14. This is the single most important operational
fact about the system.

### Concept Bank

**What it does.** Persists what a learner demonstrably knows, and seeds their next session
from it.

**Why.** A diagnostic session produces evidence about a person. Discarding it means every
return visit restarts from population priors — the same collapse to the average learner that
an exhausted probe budget produces. The bank is what stops that happening twice.

**Three rules, each of which was a decision.**

*Only probed components are banked.* An assessment that served no probes carries no evidence
about this learner; its posterior is still the population prior. Banking it would manufacture
a record of knowledge nobody demonstrated.

*Seeding replaces only P(L₀).* Learn, guess and slip describe the component and the
population, not the individual. Rewriting them from one learner's session would be fitting a
four-parameter model to one person on a handful of observations.

*`probes_served` accumulates; the verdict does not.* This is the offset `ReplayProbeSource`
starts from, so a returning learner is asked something new rather than re-shown attempts whose
evidence is already in their prior. Replacing it — which the repository originally did — lets
a third session re-serve what the second already consumed: the posterior stays arithmetically
correct while its inputs stop being independent, and confidence inflates with nothing visibly
wrong. It was fixed for the first return and silently broken for every one after, and was
found by running the demonstration rather than by reading the code.

**Verify it yourself:**

```bash
uv run --project backend python -m kda.cli.session \
    --student 131169 --failed-component division_2
```

Run it three times. The bank goes from empty to seeding priors, and the unseen-opportunity
count falls 9 → 8 → 7. Before the fix above it held at 9 → 9 → 9.

**Not built.** The signed JSON export/import between instances, which the charter scopes as a
mock of the X-Road portability path, is deferred. Nothing in the repository claims otherwise.

### HTTP API

**What it does.** Exposes tracing and the graph under `/api/v1`, with pydantic contracts and
domain-accurate error semantics.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/traces` | Trace a failed component to the earliest unmastered prerequisite |
| GET | `/api/v1/graph` | The prerequisite graph as ingested, with structural statistics |
| GET | `/api/v1/graph/components/{id}` | One component's direct prerequisites and full ancestry |
| GET | `/health` | Liveness and the mastery backend in use |

**POST for a trace.** A trace is a computation over a learner, not a fetched resource. Nothing
is written, so it is safe to repeat; it is not idempotent in the REST sense only because its
answer changes as the learner's evidence does.

**Errors are mapped in exactly one place.** Slices raise their own exceptions and know nothing
about HTTP; `kda/api/errors.py` decides what each means to a client, so a new caller cannot
invent its own interpretation. `InsufficientOpportunitiesError` is a 422 rather than a 500 —
the request is well formed, but the data cannot support the estimate it asks for, and that is
a fact about the dataset the caller should see. `MasteryBackendError` is a 503: an
installation that cannot produce trustworthy estimates should refuse to serve. Handler
registration order matters, and is commented: `ComponentNotInGraphError` subclasses
`KnowledgeGraphError`, so registering it second would report a lookup miss as a 500.

**Routers are built, not imported.** Each slice exposes `build_router(provider)` and the
composition root passes what it needs. A slice that imported `kda.api` to find its
dependencies would invert the layering ADR-0001 sets out — the composition root knows about
the slices, not the reverse. This is enforced by `lint-imports` rather than by review, after
both routers were found doing exactly that.

**Startup refuses rather than degrades.** The application will not serve on a pyBKT build
whose EM step silently yields NaN. Serving a mastery estimate from it would be worse than
serving nothing. See ADR-0003.

### Teacher dashboard

**What it does.** Takes a learner and a component they failed, runs the trace, and shows both
the reasoning and the graph it walked. This is the demo.

**Run it:**

```bash
# terminal one
cd backend && uv run uvicorn kda.api.main:app --port 8000

# terminal two
cd frontend && ./npm.sh install && ./npm.sh run dev     # http://localhost:5173
```

Use `./npm.sh`, not `npm`. WSL inherits a Windows npm shim on its PATH which shadows the
nvm-managed Node and fails with `exec: node: not found`.

Vite proxies `/api` to port 8000, so the browser stays on one origin and there is no CORS
configuration to get wrong in development or forget in production.

**What is drawn, and what is not.** Only the ancestor closure of the failed component — the
region the tracer could have walked. Drawing the whole 835-node graph would imply the walk
weighed components it never reached, and would be an unreadable hairball besides. In practice
that is tens of nodes.

**Three node states, not two.** Mastered, not mastered, and **not assessed**. The third is the
one that earns its place. `GET /api/v1/students/{id}/mastery` returns only components the
learner has actually been probed at; anything absent is omitted rather than returned at its
population prior, because a client that received a number for every component could not tell
the two apart, and a dashboard colouring the whole graph from population averages would be
showing the average learner's knowledge as though it were this one's. The states differ in
fill, border and stroke pattern rather than in hue alone, so the distinction survives
greyscale printing in a thesis and colour vision deficiency.

**The reasoning gets equal billing with the picture.** The trace log sits beside the graph:
every visited component, its posterior, its evidence source, and the verdict against a stated
threshold. The charter's case for this system over a deep knowledge-tracing model rests on the
halt being explainable, so the explanation is not tucked into a tooltip. Components whose
parameters cannot support their verdict are marked, and the report distinguishes "some
verdicts along the way are weak" from "the gap itself is weak" — those mean different things
to a teacher deciding whether to act.

**The layout is written, not imported.** `shared/lib/dagLayout.ts` assigns layers by longest
path from a source, then orders each layer by the barycentre of its prerequisites. Ties break
on the component id throughout, so the same diagnosis always draws the same way — a layout
that shifted between renders would make two screenshots of one diagnosis look like two
diagnoses. Fifteen tests cover it, including that no edge ever points backwards.

**Responses are validated, not cast.** `shared/api/parse.ts` narrows each field and names the
one that is wrong. Casting the response to its interface and trusting it would let a renamed
field travel as `undefined` until something far away rendered a blank posterior, and the
reader would blame the model rather than the transport.

**A bug this phase found.** The HTTP trace was building one shared tracer from population
priors, so it ignored the Concept Bank entirely — a returning learner was told they knew
nothing, while the same dashboard displayed their banked mastery beside it. Tracers are now
built per learner with priors seeded from the bank. Against real data, learner `131169` with
three banked components now visits one component and halts "all mastered"; an unknown learner
still gets the full 23-component cold-start walk.

**Layer discipline.** `app → pages → features → entities → shared`, downward only, enforced by
`no-restricted-imports` per layer rather than left to review — the same rule as ADR-0001 on the
backend, which had already been found slipping there.

**Not built.** The student practice flow, which is the other half of Phase 7. `entities/` holds
only `mastery-state`; `knowledge-component` and `student` are not there because they would be
empty wrappers over a string, and the charter says to create a directory when there is
something to put in it.

### Curriculum bootstrapping (pipeline built, no result yet)

**What it does.** Turns a list of concepts for one curriculum sub-domain, plus a model's
pairwise answers about them, into a candidate prerequisite DAG that a lecturer then reviews
edge by edge — and scores what they said.

**The claim under test.** That a language model can bootstrap a prerequisite graph which human
experts then validate, and that the validation data is the evidence for it. This is the
project's original contribution.

**A candidate DAG has been generated. It has not yet been reviewed by an expert**, so the
claim it exists to test is not yet supported by anything: the validation data is the evidence,
and there is none.

**Measured**, over the 26-concept linear equations sub-domain (S.1 Unit 3 and S.2 Unit 3 of the
REB syllabus), asked through OmniRoute at temperature 0 with prompt `pairwise-v1`:

| | |
|---|---|
| Ordered pairs asked | 650 |
| Answers recorded | 649 (coverage 0.998) |
| Unreadable, left unanswered | 1 |
| Asserted as prerequisite | 173 |
| Declined as unrelated | 476 |
| Edges after refinement | **170** |
| Contradictions resolved | **2** |
| Cycles broken | **1** |
| Answered by `command-a-reasoning-08-2025` | 648 of 649 |

The record is `docs/curriculum/linear-equations-proposals.jsonl`, one answer per line with the
model, prompt version, temperature and raw response that produced it.

**The self-consistency figure is the interesting one.** The model judged each of 650 ordered
pairs in isolation, with no view of the graph it was contributing to, and only 3 of its 173
assertions had to be removed to make the result acyclic. Independent pairwise judgement
produced a nearly-coherent structure without any global view.

**Two errors are already visible, and are the reason the review step exists.**
`checking a solution by substitution` is proposed as a prerequisite for 14 concepts including
`linear function`, `x intercept` and `y intercept` — a general skill treated as preceding
everything, which is backwards. And one of the two contradictions is
`steepness of a linear function` before `linear function` itself, asserted at confidence
**1.0**: maximally confident and, on the face of it, wrong.

The synthetic files in `docs/examples/` remain, and remain synthetic: the concept list carries
`# source: SYNTHETIC EXAMPLE` and every proposal records `"model": "synthetic-example"`, so a
reader who meets one downstream still learns immediately it is not evidence.

**Run the pipeline:**

```bash
uv run --project backend python -m kda.features.curriculum_authoring.cli \
    --concepts docs/examples/example-concepts.txt \
    --proposals docs/examples/example-proposals.jsonl \
    --sub-domain fractions \
    --reviews docs/examples/example-reviews.jsonl
```

**Pairwise means both directions.** Prerequisite is asymmetric, so (a, b) and (b, a) are
different questions and both are asked — which is what makes a contradiction detectable rather
than assumed away. Pairs the model calls unrelated are kept rather than dropped: a pair that
was asked and declined is evidence, and discarding it would shrink the denominator and flatter
the acceptance rate. The cost is n(n−1) calls, 870 for thirty concepts, which is why the
charter scopes this to one narrow sub-domain and why `coverage` reports what fraction was
actually asked.

**Three inconsistencies, three resolutions.** Both directions asserted at different confidence:
the weaker loses. Both at equal confidence: **both go**, because the model has said each
precedes the other with equal conviction, which establishes nothing, and inventing a winner
would put an edge in front of a lecturer that no answer supports. A cycle: the weakest edge on
it is removed, repeatedly, until acyclic. Every removal is logged with its reason — the
lecturer is judging what the model proposed, and a stage that quietly tidied the proposals
first would have them reviewing this pipeline instead of the model.

**A reviewer may reverse, not only accept or reject.** A model that finds a real relation and
points it the wrong way is failing differently from one that invents a relation, so
`direction_error_rate` is reported apart from the acceptance rate. Unreviewed edges are
reported as unreviewed rather than defaulted, which would put the reviewer's name on a
judgement they did not make.

**Two statistics, never conflated.** *Model-expert agreement* is how often the expert accepted
what the model proposed — with one lecturer, the whole quantitative result. *Inter-rater
agreement* is how often two experts agreed with each other; it says nothing about the model and
is the check on whether the task is well enough defined for the first number to mean anything.
Cohen's kappa is used for the second, over only the edges both judged, with raw agreement
reported beside it. The failure to watch for is high raw agreement with low kappa: the reviewer
accepted nearly everything, and the review confirmed little.

**Why the model is not called yet.** The proposer is a protocol; a live adapter plugs in later.
Even with it in place, results are built from a recorded file rather than from live calls: the
same prompt on the same model can differ between calls, and models are revised and withdrawn,
so a candidate DAG rebuildable only by asking again would not be reproducible from a clean
checkout. The adapter's job is to write each answer into that record with its model id, prompt
version, temperature, seed and raw response.

### The review screen

**What it does.** A lecturer opens `#/review`, names themselves, and works through the
candidate relations one at a time. Each verdict saves as it is given.

**Run it:**

```bash
cd backend
uv run alembic upgrade head

# Import a candidate for the reviewer to work through. The concept list and the proposals
# must describe the same sub-domain: pairing the real S1-S2 concept list with the synthetic
# fractions proposals imports 26 concepts and zero relations, because none of the pairs match.
uv run python -m kda.features.curriculum_authoring.import_cli \
    --concepts ../docs/examples/example-concepts.txt \
    --proposals ../docs/examples/example-proposals.jsonl \
    --sub-domain fractions

uv run uvicorn kda.api.main:app --port 8000
```

In a second terminal:

```bash
cd frontend
./npm.sh install      # ./npm.sh, not npm: see below
./npm.sh run dev      # http://localhost:5173/#/review
```

`npm.sh` runs npm from the nvm-managed Node 22. WSL inherits a Windows npm shim on its PATH
that shadows it and fails with `exec: node: not found`, so plain `npm` does not work in this
checkout. The real `linear_equations` sub-domain imports its concepts today but has no
relations to review until a model has been asked about its 650 pairs.

**One relation at a time, not a table.** A dense grid of every proposal invites clicking down
a column. Each verdict is a judgement, and it deserves the model's confidence and its raw
answer in front of it — which is what distinguishes a firm response from a hedged one the
parser flattened into a number. The raw response is one click away on every card.

**Reverse is a first-class verdict**, beside accept and reject. A model that finds a real
relation and points it the wrong way is failing differently from one that invents a relation,
and the screen reports `direction_error_rate` apart from the acceptance rate for that reason.

**What the pipeline removed is shown, not hidden.** Contradictions and broken cycles are
listed with the reason each was cut. The lecturer is judging what the model proposed, and a
stage that quietly tidied the proposals first would have them reviewing this pipeline instead.

**Both statistics update live, and stay apart.** Model-expert agreement and inter-rater
agreement have their own headings, because they answer different questions and conflating them
would be the easiest way to overstate the result. Raw agreement sits beside kappa, since kappa
is a correction to it. With one reviewer, inter-rater agreement is **absent with a note saying
why** rather than shown as zero.

**Verdicts are keyed by reviewer and edge.** Two lecturers judging the same relation leave two
rows, which is what inter-rater agreement needs; one lecturer changing their mind leaves one.
Re-importing a candidate replaces the proposals but keeps the verdicts, because a verdict is
about a relation, not about the import that carried it.

### Asking the model

**What it does.** Sweeps every ordered pair in a sub-domain, asks a language model whether the
first concept must be mastered before the second, and appends each answer to the recorded file
as it arrives.

**Through OmniRoute**, a self-hosted MIT-licensed gateway that fronts many providers behind one
OpenAI-compatible endpoint. It runs locally and needs no credentials, so no key leaves the
machine and none is required to start:

```bash
npm install -g omniroute && omniroute      # dashboard and API on port 20128
```

The adapter speaks the OpenAI-compatible chat completions API, so any other gateway works by
changing `KDA_LLM_BASE_URL` alone — the provider is configuration, not a code path.

```bash
export KDA_LLM_MODEL=auto/cheap       # no default: a result must name what produced it
# export KDA_LLM_API_KEY=...          # only if your gateway wants one
# export KDA_LLM_BASE_URL=...         # defaults to http://localhost:20128/v1

cd backend
uv run python -m kda.features.curriculum_authoring.generate_cli \
    --concepts ../docs/curriculum/linear-equations-s1-s2.txt \
    --proposals ../docs/curriculum/linear-equations-proposals.jsonl \
    --sub-domain linear_equations --limit 20      # try a few before committing to 650
```

**What answered is recorded, not what was asked for.** OmniRoute's `auto` aliases route across
providers per call, so one sweep can be answered by several different models. Each proposal
records the model the gateway reports, falling back to the requested name only when it does
not say. Recording the alias would leave the thesis unable to name what produced its result.

**Resumable, because it will need to be.** Twenty-six concepts is 650 ordered pairs, and a
free tier rate-limits long before that. Every answer is appended and flushed the moment it
arrives, and a re-run asks only what is still missing — an interrupted sweep costs nothing
already paid for. Rate limits and transient server errors are retried with exponential
backoff; a 401 is not, since it will not fix itself and retrying wastes the allowance.

**Nothing is invented when an answer cannot be read.** Models wrap JSON in code fences and add
prose, which is tolerated. A relation outside the schema, or a confidence outside [0, 1], is
not: no proposal is produced, the pair stays unanswered, `coverage` reports it, and a later
run retries it. Inventing a reading would put a fabricated answer into the evidence.

**A key, where one is needed, is a `SecretStr`** and travels in a header. It cannot reach a log
line, a traceback or an artifact through an accidental repr, and there is a test asserting
that. An empty key is legitimate rather than refused, because OmniRoute needs none.

**Why the record and not the model is authoritative.** Sampling is not reproducible even at
temperature zero, and free-tier models are revised and withdrawn without notice. The file the
sweep writes is what every later stage reads, so the thesis reports what was actually said
rather than what the model would say today. See ADR-0009.

### The learner workspace

**What it does.** Holds several learners open at once, each in its own tab, and gathers
everything recorded about one of them in a single place. `#/learner`.

**Why tabs.** A teacher works through a group, not a person: they open three learners, compare,
come back. A single-selection screen makes that a repeated search. The open set is kept locally
so it survives a reload, because losing it on a refresh is the reason people keep spreadsheets
instead.

**The layout answers three questions in order** — who is this, how are they doing, what happens
next. The rail holds identity and does not move. The spotlight leads with four figures, then the
trend, then the detail, because this screen is scanned rather than read.

**What is on it, and what each is drawn from:**

| Panel | Source |
|---|---|
| Identity rail | The register, plus banked concepts and last seen from the journey |
| Four figures | Concepts learned, answers on file, answers still usable, sessions |
| Mastery trend | Each session's mean posterior, with a faint line per concept |
| Concept by concept | Latest posterior per concept, with what the verdict rests on |
| Most recent session | Every prior → posterior move in that sitting |
| Needs attention | Concepts whose recorded answers a diagnosis has already used up |

**Three things it does that the panel will ask about.**

*Every bar carries the decision line.* In the concept table the 95% threshold is drawn on each
bar, so concepts are read against the same decision rather than against one another.

*The trend shows the average and the concepts behind it.* A bold mean with faint per-concept
lines underneath. A mean that holds steady while one concept climbs and another falls looks
like nothing happening, and the faint lines are what stop that reading.

*It refuses to overclaim.* One session is not a trend, and the chart says so rather than drawing
a line through a single point. Verdicts resting on pooled parameters are chipped as such.
Concepts with no answers left are flagged before a diagnosis is run, not after it has quietly
fallen back to population priors there.

**No invented structure.** There is no attendance, no behaviour, no grade average and no
timetable, because none of those exist in the data. Scaffolding with nothing behind it would
imply the system tracks things it does not, which is the easiest way to lose a viva.

**A bug this found.** The API tests were passing only because Postgres happened to be running.
`reserved_codes` and `known_components` were handed to the learners router as plain function
references rather than through `Depends`, so `dependency_overrides` never applied and the router
called the live ones — the tests had been exercising the real 835-concept graph all along. Both
now resolve through `Depends`, and the router's tests pass with the database down.

### The learner register, and recording what a learner answered

**What it does.** Enrols a learner under a code, takes the answers a teacher observed, and runs
a diagnosis from them. Before this, the only learners in the system were the dataset's, and the
only evidence was the Junyi problem log; there was no way to point the system at a real child.

**Run it:** `#/enrol` to register, `#/record` to enter answers and diagnose.

**No personal data, by construction.** A learner is a code the teacher assigned, a year group
and a class label. There is no name column, no date of birth, no school and no contact field —
not hidden, not optional, absent. The mapping from code to child stays in the teacher's own
register.

That is data minimisation under Law No. 058/2021 taken as a design constraint rather than
written up afterwards, and it has a practical consequence worth stating: a learner's record can
be put on a projector during a defence. A test asserts the field set, so a name cannot be added
without a deliberate decision.

**Recorded attempts are the bottom of the evidence stack.** Every posterior, the backward walk,
the Concept Bank, the journey and every figure on the evaluation screen are derived. This table
is the only thing in the system a human fills in directly.

It is append-only. A correction is a further attempt, never an edit, because a record that could
be revised after a posterior had been computed from it would make that posterior unreproducible
and leave the journey explaining numbers that no longer follow from it.

**The ordinal is load-bearing.** Each outcome carries its position in that learner's sequence at
that concept, counted from zero and continuing across sittings. The diagnostic replays attempts
in order and skips those earlier sessions consumed; an ordinal that restarted per session would
feed the same evidence in twice. The arithmetic would stay correct while its inputs stopped
being independent — confidence tightening on evidence that never existed. A unique constraint on
`(learner_code, component_id, ordinal)` is the backstop.

**No second code path.** Recorded attempts are handed to the same `ReplayProbeSource` the
dataset-backed sessions use. A learner whose evidence a teacher typed in and one whose evidence
came from the problem log are indistinguishable to everything downstream, so there is nothing to
keep in step.

**Two collisions the register refuses.** A code already registered, and — less obviously — a
code the dataset already answers to. Junyi learners hold Concept Bank entries without ever
having been registered. Registering `131169` would merge a real child's evidence with a dataset
learner's in the same rows, and nothing would raise: the posteriors would simply stop being
about either of them. Both are refused with 409 and the reason.

**A diagnosis says whether it rested on anything.** This matters more than it sounds. The walk
halts on the first concept below threshold whose own prerequisites are above it. Where nothing
has been recorded at that concept, its posterior is the population prior — what an average
learner scores, presented in a report about a named child.

The tracer is not wrong to stop there; with no evidence it has nothing better. But the response
carries `gap_rested_on_evidence` and the screen says so in a warning, alongside `unevidenced`:
the concepts the walk needed an answer at and had none. That turns a misleading result into an
actionable one — record something at these and run it again.

A real run made the point. A learner with eleven recorded answers on radicals, asked about
`solving_quadratics_by_factoring`, produced a walk of 17 concepts of which **16 had nothing
recorded**, halting on `combining_like_terms_1` at its population prior. Without that flag a
teacher would read it as a measurement.

**A bug this found.** Recording against a concept outside the graph left the foreign key to
catch it, which surfaced as an `IntegrityError` and a 500 with a database traceback. A teacher
mistyping a concept name is the ordinary case, not an exceptional one; concepts are now checked
before the write and the whole sitting is refused if any is unknown. Partial acceptance would be
worse — a teacher who mistyped the third of five would have the first two recorded, retype
everything, and silently double them.

**Marks, and why a mark is not a mastery estimate.** A teacher writes "8 out of 10", not ten
right/wrong taps, so marks go in. But a mark is not what Bayesian Knowledge Tracing consumes.
BKT reads one answer at a time and applies its learning transition after each, so later answers
weigh more than earlier ones — and a mark records how many were right, never the order.

That turns out to matter enormously. Measured on this system's own fitted parameters:

| Mark | Posterior could be | Verdict |
|---|---|---|
| 8 of 10 on `simplifying_radicals` | 99.7% to 99.8% | clear enough |
| 5 of 10 on `simplifying_radicals` | **16.3% to 90.2%** | too ambiguous |
| 3 of 8 on `multiplying_radicals` | **11.6% to 93.8%** | too ambiguous |

A middling mark is consistent with a learner who has clearly not got it and one who clearly
has, decided only by an order nobody wrote down. A high mark is safe because it reaches the
ceiling either way.

So the screen checks before it saves. A dry run returns the range, and when it is wider than a
third of the scale the screen says the mark cannot settle it and offers answer-by-answer entry
instead — at the moment the teacher types it, not after. Saving anyway is allowed; the outcomes
are derived by spreading the right answers evenly, which assumes neither decline nor
improvement, and are stored with `order_observed` false so a derived sequence can never later
be mistaken for a witnessed one. The mark is kept as written alongside them, because 7 of 10
and 14 of 20 expand differently and would read identically if recovered from the attempts.

**The ambiguity is drawn, not described.** "16.3% to 90.2%" is accurate and lands on nobody.
The range is put on a track against the mastery threshold, so the judgement is immediate: a band
crossing the line cannot decide mastery, a band clear of it can. The caption answers two
separate questions, because they come apart — whether the range crosses the line, and whether it
is narrow enough to be worth anything. A real case forced that: 3 of 8 spans 12% to 94%, never
reaching the threshold, so the learner is certainly not there yet while the mark says almost
nothing about how close they are. An earlier version reported only the crossing and captioned
that "enough to place the learner", directly beneath a chip reading "cannot settle it".

**Entry is keyboard-first.** Marking twenty answers off a worksheet should not mean twenty aimed
clicks, so `R` and `W` record right and wrong against the concept last touched, and a strip of
ticks and crosses shows the sequence as it lands. Each pip carries a glyph and a screen-reader
word as well as its colour, because status never travels as colour alone.

**Two things a property test disproved.** The bounds are computed from the two bunched
orderings — all right answers first, and all last. An earlier version asserted that
correct-first is always the lower; `hypothesis` found that when guess and slip approach zero
every answer becomes conclusive, a contradicting observation becomes impossible under the model
and freezes the posterior, and the order reverses. A second version asserted the pair brackets
every interleaving universally; that fails too at near-zero rates. The code now takes the
minimum and maximum of the two rather than trusting an ordering, and the property test is
bounded to the band real fits occupy — across the 527 fitted components the smallest guess rate
is 0.0059 and the smallest slip 0.0081, so the tested band strictly contains the operating one.
Both exceptions were found by the test rather than reasoned about.

**Slice boundaries.** `features/learners` reaches no other slice at all, enforced by a contract
as strict as `evaluation_results`. A diagnosis needs the graph, the fitted parameters and the
Concept Bank; rather than reach for them, the slice declares the shape of an answer and a
Protocol that produces one, and the composition root supplies the implementation. `lint-imports`
caught a test of mine importing `api/errors` and was right to — the HTTP mapping is now tested
in the layer that owns it.

### The evaluation screen

**What it does.** Serves the contents of `evaluation/results/` at `#/evaluation`, so the
measured results can be read without opening a JSON file, and so every figure arrives attached
to the run that produced it.

**Why it is read-only.** There is no button to start a study. A run is a long seeded job whose
configuration is part of its own record; one triggered from a browser would produce a number
with nothing behind it, which is exactly what the project's integrity rule exists to prevent.

**It computes nothing.** Every figure is a field in an artifact. A metric an artifact does not
contain is absent rather than defaulted, because a zero on screen reads as a measurement. The
per-budget verdict breakdown is the clearest case: the earlier sweep recorded verdict counts and
the later one recorded the gap's fitted parameters, and neither is filled in for the other.

**One unreadable file does not take the page down.** The results directory accumulates over a
project, and a screen that returned 500 because a stale artifact has a field the schema has
since renamed is a screen nobody trusts during a defense. Anything unusable is named with its
reason beside what did load.

**No database.** The slice reads files and nothing else, so this screen works with Postgres
down — which also means the study results survive a demo whose database will not start.

The reasoning behind the two charts, and the design and provenance rules the screen follows,
are under [Evaluation](#evaluation).

### Not yet built

The student practice flow, which is the other half of Phase 7.

## Evaluation

No number appears in this section that was not produced by a script in `evaluation/` and
recorded in `evaluation/results/` together with its commit SHA, random seed, dataset
checksums, and preprocessing configuration.

Three studies are planned. Studies 1 and 2 are measured; study 3 arrives with Phase 9.

### Study 1 — predictive accuracy (measured)

Reproduce:

```bash
uv run --project backend python evaluation/predictive_accuracy.py
```

**Method.** Learners are split, not rows: 20% of the learners on each component are held out
entirely, the parameters are fitted on the remaining 80%, and every held-out learner's
sequence is then predicted one opportunity at a time, each prediction made before its
response is seen. Predicting a held-out *opportunity* for a learner whose other opportunities
trained the model leaks information; predicting for an unseen learner is the question the
deployed system actually faces. Predictions come from the same posterior filter the backward
tracer uses, not from `pyBKT`'s own predict path, so what is scored is what will run.

**Result**, over 527 fittable components and 5,143,255 held-out predictions:

| Metric | Value |
|---|---|
| Within-component AUC (weighted by predictions) | **0.6644** |
| Within-component AUC (unweighted mean) | 0.7093 |
| Within-component AUC (median) | 0.7096 |
| Pooled AUC across all predictions | 0.7830 |
| RMSE | 0.3382 |

**Why the within-component figure is the headline.** Pooling every prediction into a single
AUC also rewards telling components apart. Predicted base rates across the graph span 0.019
to 0.975 with a standard deviation of 0.214, so a model that knew nothing about any learner
but did know each component's difficulty would already score well above chance on the pooled
set. Averaging the per-component figures removes that and leaves discrimination *within* a
component, which is what knowledge tracing claims to provide. Both are reported because
published figures differ in which they use, and a comparison across protocols is not
meaningful without saying which was computed.

0.6644 sits within the band the literature reports for standard BKT on Junyi. That is offered
as a sanity check, not as a target that was aimed at; the preprocessing here is documented in
ADR-0005 and ADR-0006 and differs from any particular published pipeline.

**Health of the fits.** No parameter landed at a bound — zero components at ≤0.001 or ≥0.999
on any of the four — so the EM converged rather than being pinned, which is the failure that
motivated ADR-0003. No fit was degenerate: the largest guess + slip was 0.8566 against the
1.0 bound. No component scored below chance; the weakest was 0.5016 and the strongest 0.9275,
with 34 of 527 below 0.60.

**Limitations.**

- A single 80/20 split, not cross-validation. Five-fold is Phase 9's job.
- Only the 527 components clearing the data floor are scored. The other 308 carry no fitted
  estimate at all, so this figure describes the part of the graph the estimator can serve,
  not the whole graph.
- One parameter set per component, shared across learners.

### Study 2 — gap-localisation accuracy (measured)

Reproduce:

```bash
uv run --project backend python evaluation/gap_localisation.py --learners 200
```

Requires the graph ingested and the fit stored, since it runs against both.

**Method.** A real learner cannot supply this number: their actual missing prerequisite is
the thing the system exists to infer, so scoring against it would assume the answer. Instead
the study removes a prerequisite it chose. For each of 200 sampled failed components, one
ancestor is drawn as the injected gap; the learner is then defined to have mastered every
relevant component except that gap and whatever depends on it. Responses are generated from
each component's own fitted parameters — a master answers correctly with probability
1 − slip, a non-master with probability guess — so the evidence has the statistical shape of
real responses rather than being uniformly right or wrong. The tracer then runs, and the
trial counts as exact only if it halts on the injected component itself.

Failed components are restricted to those with at least three estimable prerequisites. A
component with one or two gives the walk almost nothing to get wrong, and including them
would raise the figure without the tracer having done anything.

**Why the result is a curve.** Accuracy is reported against the session probe budget rather
than as one number, because the budget does not degrade the diagnosis gracefully — it moves
it. A component whose posterior cannot reach the mastery threshold within the probes the
session can still afford reads as unmastered, and the walk continues past it.

**Result**, 200 simulated learners, five probes per component, seed 20260801:

| Session budget | Exact | 95% CI (Wilson) | Mean probes | Mean components visited | Sessions hitting the budget |
|---|---|---|---|---|---|
| 5 | 0.025 | [0.011, 0.057] | 4.9 | 18.2 | 189 |
| 10 | 0.025 | [0.011, 0.057] | 9.4 | 17.4 | 174 |
| 20 | 0.055 | [0.031, 0.096] | 17.6 | 16.5 | 147 |
| 40 | 0.085 | [0.054, 0.132] | 29.2 | 12.6 | 85 |
| 80 | 0.120 | [0.082, 0.172] | 39.8 | 10.9 | 32 |
| 160 | **0.135** | [0.094, 0.189] | 44.6 | 9.7 | 0 |

At a budget of 160 no session is cut short, so 0.135 is the figure with the budget removed as
a constraint entirely. It is a poor result and it is reported as one.

**Where the other 86.5% go.** The failures are not spread evenly, and how they move with the
budget is the informative part. At a budget of 160, of 200 trials: 27 exact, 140 halting
*later* than the injected gap, 8 halting *earlier*, 14 off the path entirely, and 11 where
the tracer concluded nothing was missing.

| Session budget | Exact | Later than gap | Earlier than gap | Off path | No gap named |
|---|---|---|---|---|---|
| 5 | 5 | 9 | 45 | 130 | 11 |
| 20 | 11 | 37 | 34 | 107 | 11 |
| 80 | 24 | 114 | 11 | 40 | 11 |
| 160 | 27 | 140 | 8 | 14 | 11 |

Starving the budget produces overshoot: unprobed components sit at their priors, almost all
of which are below the threshold, so everything reads unmastered and the walk runs to a root.
That is why *off path* dominates at a budget of 5 and collapses to 14 by 160. Spending enough
probes removes that failure almost entirely — but it does not convert those trials into exact
hits. They become the opposite error: halting one or more steps *later* than the true gap,
because the injected gap itself read as mastered.

**Why the ceiling is not the budget.** The artifact records the mean fitted parameters at the
injected gap grouped by outcome. At a budget of 160:

| Outcome | n | Fitted P(L0) | Learns | Guesses | Slips |
|---|---|---|---|---|---|
| Exact | 27 | 0.493 | 0.107 | 0.379 | 0.124 |
| Later than gap | 140 | 0.684 | 0.151 | 0.443 | 0.093 |
| No gap named | 11 | 0.621 | 0.134 | 0.476 | 0.096 |

The components the tracer overshoots are those whose fits start it off believing the learner
already knows them and whose guess rate makes a wrong answer weak evidence to the contrary. A
component fitted with a guess rate near 0.44 is one an unmastered learner answers correctly
almost as often as a master does; no quantity of probes at that component will establish
non-mastery. The limit is the discriminative power of the fitted parameters, not the
traversal.

Running the study again with fifteen probes per component instead of five confirms this and
makes it worse, not better: exact accuracy falls to 0.080 at a budget of 320, and the count
halting later than the gap is *the same 140 trials*. Additional probing at a low-discrimination
component drives the posterior up, because BKT's learning transition raises it on every
opportunity while weak evidence barely lowers it. That artifact is kept alongside the first.

**Across mastery thresholds.** ADR-0007 chose 0.95 from Corbett and Anderson's mastery
criterion and asked that this study report across a range rather than at that value alone.
Exact localisation at the widest budget, same 200 learners:

| Threshold | Exact | Mean probes to halt |
|---|---|---|
| 0.80 | 0.050 | 16.0 |
| 0.85 | 0.065 | 22.1 |
| 0.90 | 0.070 | 28.0 |
| **0.95** | **0.135** | **44.6** |
| 0.99 | 0.135 | 68.8 |

The threshold picked from the literature turns out to be the one to pick on the evidence too:
0.95 beats everything below it, and 0.99 matches it only by spending 54% more probes to reach
the same answer. This is worth stating carefully — 0.95 was fixed in ADR-0007 before this
study existed, so the agreement is a check on the choice, not a justification constructed
after it. Lower thresholds do worse for the reason the rest of this section describes: they
declare components mastered on weaker evidence, so the walk halts later still.

**Against the alternatives.** A localisation rate means nothing on its own: 0.135 is either
worth having or worthless entirely depending on what the alternatives manage. The study
therefore diagnoses the same 200 learners with four other strategies, using the same BKT
estimator, the same threshold and the same budget. Only the search differs, so any difference
between two rows is a statement about how the concepts were chosen and nothing else.

Three of the alternatives ask the learner nothing, and say what accuracy costs zero questions.
The fourth probes every estimable prerequisite and then applies the tracer's own rule, so it
says what that rule achieves when search is free rather than adaptive.

At a budget of 160 and threshold 0.95, 200 learners:

| Strategy | Exact | 95% CI (Wilson) | Mean probes | Mean components assessed |
|---|---|---|---|---|
| Reteach the failed component | 0.000 | [0.000, 0.019] | 0.0 | 0.0 |
| Random estimable prerequisite | 0.015 | [0.005, 0.043] | 0.0 | 0.0 |
| Deepest estimable prerequisite | 0.050 | [0.027, 0.090] | 0.0 | 0.0 |
| Assess every prerequisite | 0.090 | [0.058, 0.138] | 146.5 | 90.5 |
| **Backward tracer** | **0.135** | [0.094, 0.189] | 44.6 | 9.7 |

Reteaching the failed component scores zero by construction, not by measurement: the study
injects the gap at an ancestor and never at the failed component itself, so the strategy cannot
be right here. It is in the table because it is current practice and because it is the only row
that asks the learner nothing at all — it sets the burden against which everything else is
spending.

**On accuracy, the tracer beats everything that asks nothing.** Its interval does not overlap
random selection's, so nine times chance is a real separation rather than a lucky sample. It
also clears the structural heuristic of teaching the most foundational prerequisite, though by
a margin thin enough to state precisely: [0.094, 0.189] against [0.027, 0.090], adjacent rather
than distant. What the tracer does not do is beat exhaustive assessment. Those two intervals
overlap across most of their range, and 200 trials cannot separate them.

**On burden, the separation is large and is the stronger result.** The tracer reaches an
accuracy indistinguishable from assessing everything while asking 44.6 questions instead of
146.5, and touching 9.7 concepts instead of 90.5 — 70% fewer questions and 89% fewer concepts.
The reason is visible in the same two rows. Exhaustive assessment spreads its 160-probe budget
across every prerequisite at roughly 1.6 probes each, which is too thin to move a posterior
anywhere; the walk spends 4.6 on each of the few concepts whose answer changes the diagnosis.
Adaptive search does not gather more evidence here, it gathers evidence where a decision
depends on it.

That is the defensible form of the claim, and it is narrower than "the system finds gaps
better". The traversal earns its place by making a diagnosis affordable to sit through, at an
accuracy no worse than testing everything and well above anything free. It does not earn it by
being accurate in absolute terms: one diagnosis in seven is exact, and the section above
explains why the ceiling is the discriminative power of the fitted parameters rather than the
search.

**What this does and does not establish.** It measures the traversal, the halt condition and
the probe budget working together on responses drawn from parameters fitted to Junyi. It does
not measure how well BKT models real people; study 1 does that, separately. The traversal
itself is sound — at a saturated budget the walk reaches the right region, with overshoot down
to 8 of 200 and off-path errors to 14 — and what remains is a measurement problem at the
individual component.

**Limitations.**

- Simulated learners, not real ones. The learner model and the scoring model are the same
  BKT parameters, which is favourable to the system in a way real learners would not be.
- The 11 trials naming no gap at all are cases where the diagnostic contradicts its own
  premise, reporting that the learner has mastered the component they are recorded as having
  failed. Every one of them has a fitted P(L0) high enough to clear the threshold on weak
  evidence.
- One injected gap per learner. Real learners have several.
- The comparison holds the estimator fixed and varies only the search, so it says what the
  traversal contributes and nothing about whether BKT is the right estimator. A better mastery
  model would move every row in the table, including the baselines.
- Exhaustive assessment is a comparator, not a ceiling. It applies the tracer's decision rule
  to every prerequisite under the same budget; a strategy that spent a larger budget, or spent
  it more cleverly, is not represented.
- The two artifacts written on 2 August record their commit with a `-dirty` suffix: the study
  script was still untracked when they ran, so the SHA they name does not contain the code that
  produced them. Both configurations have since been re-run from a clean tree — A at `bdb2942`,
  B at `be2aea7` — and each reproduced every recorded value exactly, the same hits, mean probes
  and mean concepts visited at every threshold and budget point, across the commits in between.
  The original artifacts are kept rather than deleted and still show as unreproducible on
  screen, because they were; keeping them beside the re-runs is what makes the reproduction
  something a reader can check rather than a claim they have to accept.

### Study 3 — not yet measured

The usability instrument (System Usability Scale, 5–8 participants) and the expert review of
the bootstrapped CBC DAG arrive with Phase 9.

### Reading the results on screen

The results above are also served at `#/evaluation`, read back from the same artifacts in
`evaluation/results/`.

The screen computes nothing. Every figure it shows is a field in a file on disk, and any
figure an artifact does not contain is absent rather than defaulted — a metric filled in with
a zero would look measured. A study with no artifact says it has not been measured and gives
the command that would measure it, which is why usability appears on the page as an explicit
gap rather than being left off it.

There is no button to start a run. A study is a long seeded job whose configuration is part of
its own record; one triggered from a browser would produce a number with nothing behind it.
Runs happen in a terminal, and the page shows what they left.

Each result carries the run that produced it: the commit, the seed, the dataset checksums, the
duration, and the artifact filename. A run whose commit ends `-dirty` is called out on the face
of the result, because the code that produced it is not the code that commit holds, and it
therefore cannot be reproduced from the SHA it names. A run recording no commit at all counts
the same way: a tree nobody could verify must not read as a tree someone did. The two
gap-localisation artifacts from 2 August are in that state; see the note under study 2.

What the suffix means is worth stating precisely, because getting it wrong in either direction
costs something. It marks a working tree carrying source the commit does not contain. It does
not mark the results directory: a study writes its artifact there as it finishes, so the second
of two studies run back to back would otherwise be stamped unreproducible on the strength of
the first one's output, with nothing about the code having changed. That is measured against
the run's inputs, not its outputs, and `kda/platform/provenance.py` holds the single copy of
the rule.

Every artifact is shown, not just the newest per study. Configurations answering different
questions sit side by side — one sweeps the mastery threshold, the other sweeps the probe
budget more deeply — and so does a re-run against the original it reproduces, which is what
makes the reproduction visible rather than merely claimed.

Two charts carry the results, and both are single-hue by construction:

- **Per-component AUC distribution.** The headline is one number over 527 separate fits, and
  the first question it invites is how many concepts sit near chance. A histogram answers that
  directly. Binning happens in the browser so the bucket width stays a presentation choice; the
  count in each bar is a count of rows in the artifact.
- **Exact-gap rate against probe budget.** Small multiples, one panel per threshold, rather
  than five lines in one plot. The emphasis form — one series coloured, the rest grey — was
  rejected after running the palette validator: four grey lines cannot be told apart, so series
  identity would have rested on nothing. One panel per threshold gives each panel a single
  series, which needs no legend at all, and a shared y-scale is what makes the panels
  comparable. The shaded band is the Wilson interval; at 200 simulated learners a 1% rate rests
  on two successes, and a bare line invites reading differences the data cannot support.

The endpoint is `GET /api/v1/evaluation/studies`. It reads the directory on every request, so a
run finished in a terminal appears on a page refresh, and it touches no database — the
evaluation screen works with Postgres down.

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
- Baker, R. S. J. d., Corbett, A. T., & Aleven, V. (2008). More accurate student modeling
  through contextual estimation of slip and guess probabilities in Bayesian knowledge
  tracing. *Proceedings of the 9th International Conference on Intelligent Tutoring
  Systems*, 406–415. (Model degeneracy.)
- Badrinath, A., Wang, F., & Pardos, Z. (2021). pyBKT: An accessible Python library of
  Bayesian Knowledge Tracing models. *Proceedings of the 14th International Conference on
  Educational Data Mining*.
- Chang, H.-S., Hsu, H.-J., & Chen, K.-T. (2015). Modeling exercise relationships in
  e-learning: A unified approach. *Proceedings of the 8th International Conference on
  Educational Data Mining*. (Junyi Academy dataset.)

## Licence

MIT. See [LICENSE](LICENSE).
