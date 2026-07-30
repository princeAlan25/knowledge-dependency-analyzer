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

### Everything else

*Not yet built.* Phases 3 through 10 add the backward tracer, diagnostic probes, the Concept
Bank, the HTTP API, the frontend, and the Rwandan CBC curriculum bootstrapping. Each gets a
section here as it lands.

## Evaluation

No number appears in this section that was not produced by a script in `evaluation/` and
recorded in `evaluation/results/` together with its commit SHA, random seed, dataset
checksums, and preprocessing configuration.

Three studies are planned. Study 1 is measured; studies 2 and 3 arrive in Phase 9.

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

### Studies 2 and 3 — not yet measured

Gap-localisation accuracy (simulated learners with an injected known missing prerequisite)
and a usability instrument arrive in Phase 9.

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
