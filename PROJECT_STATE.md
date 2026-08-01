# Project State

**Last updated:** 2026-07-29  **Commit:** `main` is a08a076  **Days to feature freeze (Aug 27):** 29  **Days to deadline (Aug 31):** 33

## Phase

Phase 1 of 10 — Junyi ingestion and the prerequisite DAG. Three days ahead of the Aug 1
build window.

## Complete

- [x] **Phase 0 — repository foundation.** Merged to `main` via PR #1 (`60fc346`) and PR #2
      (`7b700a0`, `5fe6c3a`). Toolchain, quality gate, Postgres, Alembic, CI, charter,
      ADR-0001 through 0003, README skeleton, and the `kda.features.mastery` backend guard
      with its parameter-recovery suite. CI green on both merges.
- [x] **Development environment.** Merged via PR #3 (`9340bf4`). Working copy moved into the
      WSL filesystem, virtualenv back at the default `backend/.venv`, git identity and
      credential helper configured in WSL, pre-commit hooks installed and verified to block
      a bad commit. ADR-0004.

## In flight

Branch: `feature/backward-tracer`
Goal: Phase 3 — the diagnostic walk from a failed component to the earliest unmastered
prerequisite.

Done so far:
- `features/backward_tracing/` — `BackwardTracer`, `TraceResult`, `TraceStep`, `Evidence`,
  the `MasteryProvider` and `PrerequisiteSource` protocols, `TraceDepthExceededError`
- The halt condition: the gap is an unmastered component whose direct prerequisites are all
  mastered — the earliest thing the learner does not know but is equipped to learn. Neither
  the first unmastered ancestor (which may rest on a hole) nor the deepest (which sends a
  secondary learner back to counting).
- Mastery threshold single-sourced in `Settings` at 0.95, Corbett and Anderson's criterion
- ADR-0007 recording the halt condition, the threshold, and the pooled-parameter decision
- 14 tests, 4 of them hypothesis property tests over random DAGs: the walk terminates and
  never revisits, the gap is unmastered with every prerequisite mastered, the gap is always
  the start or one of its ancestors, and tracing is deterministic

- `features/mastery/models.py`, `repository.py`, `provider.py`, `fit_cli.py` and migration
  `39b5e7fd0590` — fitted parameters persisted to `bkt_parameters`, with database
  CHECK constraints refusing a degenerate set (guess + slip >= 1) as a second line of defence
  behind the estimator, and `StoredParameterMasteryProvider` supplying the tracer
- Pooled fallback implemented: components the data cannot support are stored with the mean of
  every fitted set and marked `pooled`, so the tracer has an entry for every graph component
  and can always say which kind of evidence a verdict rests on
- 12 further tests; 127 in the suite, no skips

- Fit run and a real trace demonstrated on 2026-08-01; see *First real trace* below

Remaining: the **full** fit over all 527 fittable components, roughly 55 minutes. Only 80 are
fitted so far, so the trace above is driven by topology rather than by evidence.

Awaiting: Prince's review.

## DEFECT: fit_cli persists once at the end, so an interrupted run loses everything

The full fit was attempted on 2026-08-01 with 34 GB free. It fitted **341 of 527** components
over roughly an hour and then died without writing the summary line or its return code — the
WSL process was killed, not the program. Because `fit_cli` accumulates every parameter set in
memory and calls `replace_all` once at the very end, **all 341 fits were lost** and the table
still holds the 80 from the bounded run.

Disk fell from 34 GB to 24 GB during the run, so WSL consumed about 10 GB while fitting. Disk
was not exhausted this time, which points at memory pressure growing the swap file rather
than at the earlier out-of-space failure. Something in the loop is not releasing memory
across 341 pyBKT fits; the parameters themselves are tiny, so the leak is in the observation
frames or the model objects.

Two things to fix before attempting this again, in order:

1. **Persist incrementally.** Fit in batches of roughly 25 and upsert each batch, so an
   interrupted run keeps its progress and can resume. `replace_all` needs to become an
   upsert, or the CLI needs a `--resume` that skips components already stored.
2. **Release memory between fits.** Drop the observation frame and the pyBKT model at the end
   of each iteration and confirm resident memory is flat across a few hundred fits before
   running the full set again.

Until then the stored table holds 80 fitted and 755 pooled components, which is enough to
demonstrate the tracer but not enough for any claim about a real diagnostic path.

## Phase 6 — HTTP API, 2026-08-01

Branch `feature/http-api`. `kda/api/main.py` is a composition root and nothing else: it wires
routers, error handlers and logging, so the whole HTTP surface is readable in one short file
and a slice can be removed by deleting one line.

- `POST /api/v1/traces` returns the gap together with every step, its posterior, and whether
  the evidence behind it was fitted or pooled. The explanation is part of the response rather
  than something a caller has to reconstruct.
- `GET /health` reports the mastery backend, and startup refuses to serve on a pyBKT build
  whose EM produces NaN, per ADR-0003.
- `kda/api/errors.py` is the single place that maps domain errors to status codes. Slices
  raise their own exceptions and know nothing about HTTP. `InsufficientOpportunitiesError` is
  422 rather than 500: the request is well formed, but the data cannot support the estimate,
  and that is a fact about the dataset the caller should see. `MasteryBackendError` is 503.
- `kda/platform/logging.py` configures `structlog` at last — JSON when not attached to a
  terminal, human-readable when someone is watching. The tracer's log is the audit trail, so
  it has to be machine-readable in production.

Verified against the running application, not only the test client: `/health` reports
`compiled`, a real trace for learner 52505 returns `adding_and_subtracting_radicals` after 20
components with per-step posteriors, and an unknown component returns 404 rather than 500.

The OpenAPI document is asserted in a test rather than assumed accurate, since the charter
asks for it to be correct.

### Not built yet in this phase

Routers for the other slices. Only backward tracing is exposed, because it is the one the
frontend needs first and the one the demo turns on. Diagnostics, the Concept Bank and the
graph itself still have no HTTP surface.

## Phase 5 — Concept Bank, 2026-08-01

Branch `feature/concept-bank`. Migration `edc29892e551` adds `concept_bank_entry`, keyed by
(learner, component), holding the posterior, the mastery verdict, how many probes produced it,
and whether the parameters behind it were fitted or pooled.

Two rules make it a record rather than a cache:

- **Only probed components are banked.** An assessment that served no probes still carries the
  population prior, so storing it would manufacture a record of knowledge nobody demonstrated.
- **Seeding replaces only `P(L0)`.** Learn, guess and slip describe the component and the
  population; rewriting them from one learner's handful of observations would be fitting a
  model to one person.

### The gate: a returning learner starts better off

Learner `52505`, target `solving_quadratics_by_factoring`, probe budget 10 both times:

| Visit | Visited | Probes | Budget exhausted | Gap |
|---|---|---|---|---|
| 1, nothing banked | 20 | 10 | **yes** | `adding_and_subtracting_radicals` |
| 2, priors seeded | 1 | 1 | no | none — reads as mastered |

Three components were banked from visit 1 — the only three actually probed. On return the
target starts at its banked 0.8090 rather than the population 0.3336, so one further correct
answer carries it over the threshold. Evidence accumulates across sessions instead of being
thrown away, which is exactly the fix for the budget degradation Phase 4 exposed.

### Resolved 2026-08-01: probe ordinals now carry across sessions

`ReplayProbeSource` takes `already_served`, and the offsets come straight from the Concept
Bank, which was already recording `probes_served` per component. No new table was needed —
the data to fix it was in the bank all along. A returning learner is now asked the next
unseen opportunity rather than re-shown answered ones.

Seven tests cover it, including that a resumed probe returns the *correct* response for its
ordinal: replaying `[T,F,T,F,T]` from zero after three served would wrongly give `True` where
the real fourth attempt was `False`. That is the shape of the bug — not a crash, a quietly
wrong input.

### The limitation as originally found

`ReplayProbeSource` numbers probes from zero each session, so **visit 2 replays attempts that
visit 1 already used**. The learner is being counted twice on the same evidence, which is why
a single probe was enough to tip the verdict. The posterior is arithmetically right given its
inputs, but the inputs are not independent.

Nothing in the bank fixes this: it needs the probe source to know which opportunities a
learner has already been served. That is a small change — carry served ordinals per (learner,
component) — but it must be made before Phase 9 measures anything, or a returning-learner
study would report accuracy inflated by double-counted evidence.

Recorded rather than fixed now because it belongs with the session persistence Phase 6 will
need anyway.

### Not built yet

The signed JSON export/import mock between two instances. The charter scopes it as a mock and
lists it first in the order of sacrifice if time runs short; the persistence and seeding above
are the parts the thesis argument rests on.

## Phase 4 — diagnostic probes, 2026-08-01

Branch `feature/diagnostic-probes`. A probe is one opportunity at one component. Junyi ships
no item bank, so a probe **replays a real held-out attempt** rather than inventing one:
every response reaching a posterior is an outcome a real learner produced, which keeps
Phase 9 reproducible from the dataset alone. Authored items for the CBC sub-domain arrive in
Phase 8 behind the same `ProbeSource` protocol. Decided with Prince on 2026-08-01.

The tracer is unchanged. `ProbingMasteryProvider` satisfies the `MasteryProvider` protocol
the tracer already depends on, so asking the learner is substituted for reading a prior
without the traversal knowing. It probes a component until the posterior clears the
threshold, the attempts run out, or a limit is hit — stopping early once the verdict is clear,
which is what makes the session adaptive rather than fixed-length.

### End-to-end session against real data

Learner `52505`, selected as someone who answers `solving_quadratics_by_factoring` mostly
incorrectly and has history at 99 of the 140 relevant components:

| Probe budget | Visited | Probed | Probes served | Gap | Budget exhausted |
|---|---|---|---|---|---|
| 30 | 13 | 5 | 22 | `graphing_points_2` | no |
| 10 | 20 | 3 | 10 | `adding_and_subtracting_radicals` | **yes** |

**The budget changes the diagnosis, and that is the finding worth carrying.** With room to
ask, the session names `graphing_points_2` — a specific, actionable gap reached through
evidence. With a tight budget it runs out of questions, falls back to population priors, and
walks to the same root that every cold-start learner is sent to. An under-resourced
diagnostic does not fail loudly; it quietly degrades into the average answer.

Phase 9 should measure this directly: gap-localisation accuracy against probe budget. The
curve is more informative than any single accuracy figure, and it is the evidence for
whatever budget the system ships with.

Also visible in that session: several visited components show an unchanged posterior because
this learner has no recorded attempts there. Real histories are sparse against a 835-component
graph, and that sparsity is itself a constraint on how much any session can learn.

## Graph-wide trace audit, 2026-08-01 — investigated, no code change

Traced all 835 components as start points against the fully fitted parameter set, with
cold-start learners.

| | |
|---|---|
| Mean components visited | 14.7 |
| Median | 13 |
| Maximum | 41 |
| Starts already mastered (no gap) | 12 |
| Distinct gaps named | 101 |

The halt condition holds up across the whole graph, not just the three components sampled
earlier: a median of 13 assessments against ancestor counts reaching 211.

**But the gaps concentrate sharply.** Two components absorb two thirds of all traces:

| Gap | Traces | Share | Root? |
|---|---|---|---|
| `writing_and_interpreting_decimals` | 359 | 43.0% | yes |
| `adding_and_subtracting_radicals` | 198 | 23.7% | yes |
| `multiplication_0.5` | 39 | 4.7% | no |

This was investigated as a possible defect and is not one. Every learner traced here is
cold-start, so each posterior is that component's population `P(L0)` and the walk is fully
determined by topology plus priors. Two low-prior roots reachable from most of the graph will
therefore absorb most walks. It is the correct answer to "what would you diagnose knowing
nothing about this person", and it is precisely what Phase 4's probes exist to replace.

`adding_and_subtracting_radicals` is a root only because ADR-0005 removed its single
prerequisite to break the radicals three-cycle. The direction chosen there is supported by
the dataset's own annotators, who place it before `simplifying_radicals` at 7.56 of 9, so the
edge removal stands. What is new is the measurement of its reach: that one preprocessing
decision determines the endpoint of nearly a quarter of all cold-start traces, which is worth
stating whenever the cycle-breaking is defended.

**Consequence for Phase 9, recorded now so it is not discovered late.** The gap-localisation
study must give its simulated learners varied response histories. Simulated learners with no
responses would produce a study measuring graph topology rather than diagnostic accuracy, and
the resulting number would look like a result while meaning nothing.

## Fixed: the test suite was destroying the working database, 2026-08-01

`pytest` wiped all 835 rows out of `bkt_parameters`, discarding a 46-minute fit. The
database-backed tests truncated their tables in teardown and were pointed at the **working**
database, so any run of the suite destroyed real data. It would have done the same during a
live demo.

`backend/conftest.py` now creates a throwaway `kda_test` database for the session, runs every
database-backed test against it, truncates between cases there, and drops it at the end. The
working database is never touched.

Verified rather than assumed: a canary row was inserted into `bkt_parameters`, the full suite
run, and the row was still present afterwards with no `kda_test` database left behind.

The lesson generalises beyond this project: a test that truncates must own its database.

## Full fit and data-completeness verification, 2026-08-01

The whole graph is now fitted. `fit_cli` ran to completion in **45.9 minutes**, storing all
**835 components: 527 fitted, 308 pooled**.

**Every row of the log is accounted for.** Summing `opportunities` across the stored
components gives **25,925,992**, exactly the row count in the reduction report. No attempt
was silently dropped between the 2.49 GB source CSV, the Parquet, the in-memory attempt log,
and the database.

| Check | Result |
|---|---|
| Opportunities summed from the database | 25,925,992 |
| Rows in the reduced log | 25,925,992 |
| Graph components / stored rows | 835 / 835 |
| Degenerate parameter sets stored | 0 (the schema forbids them) |
| Fitted parameters pinned at a bound | 0 |

Pooled parameters over the 527 fitted sets: `prior=0.4901 learns=0.1326 guesses=0.3075
slips=0.1362`.

### Traces against the fully fitted graph

Cold-start learners, so each posterior is that component's fitted P(L0):

| Failed component | Ancestors | Visited | Fitted evidence | Gap |
|---|---|---|---|---|
| `solving_quadratics_by_factoring` | 139 | 20 | 16 of 20 | `adding_and_subtracting_radicals` |
| `chain_rule_1` | 211 | 13 | 8 of 13 | `adding_and_subtracting_radicals` |
| `multiplying_and_dividing_negative_numbers` | 66 | 17 | 15 of 17 | `writing_and_interpreting_decimals` |

`chain_rule_1` is the striking one: 211 candidate gaps reduced to 13 assessments. The walk is
now driven by real per-component posteriors ranging from 0.25 to 0.77 rather than by a
uniform prior, so the pruning reflects evidence rather than topology alone.

Two observations worth carrying forward. First, `adding_and_subtracting_radicals` is a root
in the pruned graph — the cycle-breaking edge in ADR-0005 removed its only prerequisite — so
it terminates any walk that reaches it, which is why two different targets land there.
Whether that is pedagogically right deserves a look before the evaluation leans on it.
Second, a cold-start learner is diagnosed from population priors alone; these numbers
describe the model's default posture, not any individual, and Phase 4's probes are what
replace that with evidence about a person.

## First real trace, 2026-08-01

Ran end to end against the Junyi graph with 835 components stored (80 fitted, 755 pooled)
and the threshold at 0.95.

Starting from `solving_quadratics_by_factoring`, which has **139 ancestors**:

| Learner | Visited | Gap |
|---|---|---|
| Cold start, no responses | **20 of 140** | `adding_and_subtracting_radicals` |
| Mastered the fitted arithmetic | **5** | `multiplying_expressions_0.5` |

This answers the question the graph statistics raised. The halt condition prunes hard: a
learner facing 139 candidate gaps is assessed at 20 components, and one with demonstrated
mastery at 5. That is a tolerable diagnostic session rather than an interrogation, and it is
the argument for the whole approach made concrete.

The audit trail reads as intended, each step carrying its posterior and whether the estimate
was fitted or pooled:

```
solving_quadratics_by_factoring p=0.4942 [pooled] NOT mastered
  factoring_polynomials_1 p=0.4942 [pooled] NOT mastered
    multiplying_expressions_1 p=0.4942 [pooled] NOT mastered
      multiplying_expressions_0.5 p=0.4942 [pooled] NOT mastered
        adding_and_subtracting_polynomials p=0.6380 [fitted] NOT mastered
```

**Caveat, and it is a large one.** Only 80 of 835 components are fitted, so most posteriors
in that trace are the pooled prior of 0.4942 and the walk is being driven by graph topology
rather than by evidence about a learner. This demonstrates the mechanism, not a clinically
meaningful path. The full fit over all 527 fittable components takes roughly 55 minutes and
has not been run; until it is, no claim should be made about the depth or identity of a real
gap.

## RESOLVED: WSL crashed for want of disk space on C:

`uv run python -m kda.features.mastery.fit_cli` cannot complete. WSL2 terminates mid-run
with `Wsl/Service/0x80072746`, taking the whole VM with it. This is not the program failing:
the Linux VM is being killed.

The cause is `C:`. It reached **0.41 GB free** of 237.7 GB. WSL2 keeps its virtual disk and
its swap file there, and loading the 25.9M-row attempt log needs roughly 1.8 GB resident, so
the VM cannot grow into the space it needs.

Clearing `%LOCALAPPDATA%\Temp` and the stale Windows `uv` cache recovered 2.2 GB, taking `C:`
to 2.61 GB. **That was still not enough** — the fit crashed WSL again at that level.

What is left to try, in order of safety:

1. Compact the Ubuntu VHDX at
   `C:\Users\PrinceAlan\AppData\Local\wsl\{3a0f621e-...}\ext4.vhdx`. It is 4.77 GB allocated
   against roughly 4.2 GB used inside; sparse files do not shrink when data is deleted, so
   compacting should return the difference. Needs `wsl --shutdown` first.
2. `Downloads` holds 1.82 GB and is Prince's to judge.
3. A `.wslconfig` capping WSL memory and swap would reduce the pressure, at the cost of less
   RAM for fitting.

Nothing in the repository was at risk: the tree stayed clean, everything was pushed, and the
crash lost only the in-progress fit.

**Resolved on 2026-08-01.** `C:` now reports 37 GB free, so the fit runs. Compacting the
VHDX was attempted and is not possible from here — `diskpart` requires elevation — but it
proved unnecessary. Keep an eye on this: the frontend toolchain in Phase 7 will want space
again, and the failure mode is the whole Linux VM dying rather than a clean error.

## Completed phase (merged)

Branch: `feature/bkt-engine` — merged via PR #6, #7 and #8, CI green.
Goal: Phase 2 — wrap pyBKT behind a `MasteryEstimator` protocol, fit per knowledge component,
enforce the data floor.

Done so far:
- `features/mastery/problem_log.py` — streams the 2.49 GB Junyi problem log, projects the
  five columns BKT reads, writes Parquet, reports the SHA-256 of source and output
- `features/mastery/reduce_cli.py` — the entry point Colab invokes; writes a JSON artifact
  naming both checksums and the producing commit
- ADR-0006 and `docs/runbooks/reduce-problem-log.md`
- Fixed a `.gitignore` defect: `data/raw/` contains a slash so git anchored it to the
  repository root and it did **not** match `backend/data/raw/`. A 140 MB Parquet would have
  been committable. Now `**/data/raw/`, verified at both depths.
- 16 tests for the reduction; 71 in the suite

- `domain/probability.py` — `Probability`, a value object refusing NaN and anything outside
  [0, 1], because BKT's failure mode is a NaN that looks like a number all the way to the
  report
- `features/mastery/posterior.py` — `BktParameters`, the conditioning and learning steps,
  `trace`, `probability_correct`, and a `is_degenerate` check for guess + slip >= 1. Written
  independently of pyBKT so the tracer can update a posterior probe by probe without a model
  object, and so the invariants are property-testable without fitting anything
- `features/mastery/attempts.py` — `AttemptLog` over the Parquet, coverage per component,
  and the data floor
- `features/mastery/estimator.py` — the `MasteryEstimator` protocol, `FittedParameters`, and
  `fit_component`, which refuses thin data before fitting and a degenerate result after
- `InsufficientOpportunitiesError`, `UnknownKnowledgeComponentError`, `DegenerateFitError`
- 19 new tests, 8 of them hypothesis property tests; 90 in the suite

- `features/mastery/evaluation.py` and `evaluation/predictive_accuracy.py` — held-out
  predictive accuracy, splitting **learners** rather than rows, and predicting through the
  same posterior filter the tracer will use rather than pyBKT's own predict path
- Every run writes a timestamped artifact to `evaluation/results/` holding the metric, the
  commit, the seed, the source and reduced dataset checksums, and the full preprocessing
  configuration. A capped run is marked `partial` and must not be quoted.
- 12 further tests covering split determinism, order-independence, disjointness, and that
  each prediction is made before its response is seen

Awaiting: Prince's review.

## Completed phase (merged)

Branch: `feature/junyi-ingestion` — merged via PR #4 and #5, CI green.
Goal: Phase 1 — parse the Junyi exercise table into a validated prerequisite DAG, report its
structure, and persist it.

Done so far:
- `domain/knowledge_component.py` — `KnowledgeComponentId`, the first shared domain type
- `features/knowledge_graph/` slice: `junyi.py` (CSV parsing), `graph.py`
  (`PrerequisiteGraph`, validated acyclic at construction, plus `GraphStatistics`),
  `models.py`, `repository.py` behind a `Protocol`, `service.py`, `cli.py`, `errors.py`
- First Alembic migration `d7d2801441a3`, autogenerated then tidied, verified to apply,
  reverse, and re-apply cleanly
- CI now runs a Postgres service and asserts the connection before the suite, so a
  `requires_database` skip cannot read as a pass — the same pattern as the mastery guard
- ADR-0005 recording the preprocessing decisions; README feature section written
- 44 tests pass, including 11 graph tests of which 5 are hypothesis property tests

- Ingested the real exercise table on 2026-07-29; statistics below, ADR-0005's open question
  resolved against the data, README updated with the measured figures

The Phase 1 gate is met in full, against real data rather than fixtures.

## Phase 1 measured results

Source `junyi_Exercise_table.csv`, SHA-256
`13292cc2c809985abbacedaba434e39aeb02a7fcb2a32f17b60c4d3f4d769546`. Reproduce with
`uv run python -m kda.features.knowledge_graph.cli <path> --dry-run`.

| | |
|---|---|
| Rows / distinct components | 837 / 835 |
| Declared edges / excluded / graph edges | 981 / 3 / 978 |
| Roots / leaves / isolated | 98 / 292 / 59 |
| Longest prerequisite chain | 65 edges |

Areas: arithmetic 301, algebra 257, geometry 161, probability-statistics 40,
analytic-geometry 30, biology 12, calculus 10, unlabelled 19.

All 981 declared prerequisite names resolved to rows in the table, which confirms the
comma-separator reading rather than merely assuming it.

The longest chain runs `count_one_by_one_1` to `chain_rule_1`, and
`solving_quadratics_by_factoring` has 139 ancestors. Those two figures are the argument for
the whole project and belong in the thesis introduction.

These are structural statistics of the dataset. **No model has been fitted and no predictive
metric has been measured**; that is Phase 2 and Phase 9. `evaluation/` still does not exist.

## The dataset is cyclic; three edges excluded

Answered on 2026-07-29, having been open when ADR-0005 was written: the published relation
is **not** acyclic. Two self-loops (`number_sense_length_l1`, `proportions_1`) and one
three-cycle among `simplifying_radicals`, `adding_and_subtracting_radicals` and
`radical_multiplication_and_division`.

Decided with Prince: exclude the self-loops as unambiguous data errors, and break the
three-cycle by removing `simplifying_radicals -> adding_and_subtracting_radicals`, which is
the one edge the dataset's own annotations contradict —
`relationship_annotation_training.csv` scores the opposite direction 7.56/9 across nine
annotators. Exclusions are enumerated by name in `preprocessing.py` with their reasons, not
derived by a cycle-breaking heuristic whose output could shift with iteration order.

Caveat carried forward: that direction rests on one annotated pair judged by nine people.
Three edges of 981 are affected, all in one topic.

## Dataset acquisition

Decided 2026-07-29: the 2015 Chang et al. release, obtained by Prince from PSLC DataShop
(dataset 1198, free account and terms acceptance required, so it cannot be scripted).

Obtained 2026-07-29, in `C:\Users\PrinceAlan\Downloads\junyi`:
`junyi_Exercise_table.csv` (139,957 bytes), `relationship_annotation_training.csv`,
`relationship_annotation_testing.csv`.

`junyi_ProblemLog_original.csv` (2,668,566,436 bytes, 25,925,992 rows) lives in Google Drive
under `MyDrive/Junyi/` and **stays there**. It cannot be held locally: `C:` has 3.8 GB free
of 237.7 GB, and the WSL virtual disk grows into that same volume despite reporting 953 GB
available. Decided with Prince on 2026-07-29 — see ADR-0006 — that it is reduced once in
Colab to the five columns BKT reads and downloaded as Parquet, with fitting and every
reported number staying local on the pinned 3.11 environment.

**Reduction run against the real file on 2026-07-30**, in Colab at commit `2a76e12`:

| | |
|---|---|
| Rows read | 25,925,992 — exactly the published count |
| Distinct users | 247,606 |
| Distinct exercises | 722 |
| Null `correct` / null `time_done` | 0 / 0 |
| `time_done` encoding | epoch microseconds |
| Size | 2,668,566,436 → 316,448,915 bytes (8.4x smaller) |
| Source SHA-256 | `a7c99ede1f9b19648fdcd953b6ca0b0282bd31f2f913bd9d26b23aa9fcb36a25` |
| Output SHA-256 | `67f77fb60fb968eb21e467b549da335e1731d1f829bb21def1a6ea0248eaec85` |

Every row parsed, no nulls in the two columns BKT depends on, and the numeric reading of
`time_done` confirmed. The 8.4x ratio is lower than the 17.7x the synthetic scale test
predicted, which is expected — synthetic rows repeat more than real ones. 316 MB is roughly
8% of the remaining space on `C:`.

## Coverage of the graph by the log, measured 2026-07-30

The Parquet was downloaded to `backend/data/raw/` and its SHA-256 verified against the
report: `67f77fb60fb968eb21e467b549da335e1731d1f829bb21def1a6ea0248eaec85`, matching.

| | |
|---|---|
| Graph components | 835 |
| Components appearing in the log | 722 |
| Components with no attempt data | 113 |
| Log exercises absent from the graph | 0 |
| Distinct (component, student) pairs | 2,289,789 |

The two files are consistent: every exercise in the log is a component in the graph.

**How many components can actually be fitted** depends on how the charter's floor — "roughly
50 students and sequence length around 15" — is read. Measured three ways:

| Reading | Components |
|---|---|
| A: at least 50 students, any sequence length | 668 |
| B: at least 50 students **each** with at least 15 opportunities | 527 |
| C: at least 750 total observations | 639 |

Reading B is the strictest and the most faithful to the wording, and is the working
assumption until Phase 2 measures convergence directly. On that reading **527 of 835
components are fittable and 308 are not** — 113 for want of any data and 195 for want of
enough.

A first attempt at this used *mean* opportunities per student and reported only 99 fittable.
That was wrong and is recorded here because the error is instructive: most students attempt
an exercise a handful of times, so the mean is dragged down even for the busiest components.
`addition_1` has 73,554 students at a mean of 12.2 attempts, which fails a mean-based floor,
yet 11,253 of those students have 15 or more attempts, which is ample. Count the students
who clear the bar, not the average.

**The open decision:** 308 components — 37% of the graph — cannot carry a fitted mastery
estimate. The backward tracer needs defined behaviour when it reaches one, and the choice
changes what the system reports as the gap. Not yet decided; see *Open questions*.

The estimator confirms the count independently: `AttemptLog.fittable()` reports 527 of the
722 logged components at the default floor.

## Study 1 measured, 2026-07-30 — predictive accuracy

`evaluation/predictive_accuracy.py`, seed 20260801, 527 fittable components, 5,143,255
held-out predictions, 29 minutes.

| Metric | Value |
|---|---|
| Within-component AUC, weighted by predictions | **0.6644** |
| Within-component AUC, unweighted mean | 0.7093 |
| Within-component AUC, median | 0.7096 |
| Pooled AUC across all predictions | 0.7830 |
| RMSE | 0.3382 |

The pooled figure came out first and is misleading on its own. Predicted base rates across
components span 0.019 to 0.975 with sd 0.214, so pooling every prediction into one AUC
rewards telling components apart as much as discriminating between learners within a
component — a model knowing only each component's difficulty would score well above chance.
The weighted per-component figure removes that and is the headline. Both are recorded, in the
artifact and the README, because published numbers differ in which they use and a
cross-protocol comparison means nothing without saying which was computed.

0.6644 falls inside the band the charter cites for standard BKT on Junyi. That is a sanity
check and not a target; the preprocessing is documented in ADR-0005 and ADR-0006 and matches
no particular published pipeline.

Fit health, which is what ADR-0003 exists to protect: **no parameter at a bound** on any of
the four (zero components at <=0.001 or >=0.999), so EM converged rather than pinning; **no
degenerate fit**, largest guess + slip 0.8566 against the 1.0 bound; no component below
chance, range 0.5016 to 0.9275, with 34 of 527 below 0.60.

Caveats: a single 80/20 learner split rather than cross-validation, which is Phase 9's job;
and only the 527 fittable components are scored, so this describes the part of the graph the
estimator can serve rather than the whole graph.

## First real fits, 2026-07-30

Loading the whole log takes 12.8 s and 1.8 GB resident, which fits this machine comfortably.
Three components fitted end to end through `fit_component`, none degenerate:

| Component | Students | Qualifying | Opportunities | prior | learns | guesses | slips | Fit time |
|---|---|---|---|---|---|---|---|---|
| `addition_1` | 73,554 | 11,253 | 895,736 | 0.9818 | 0.0354 | 0.5811 | 0.0316 | 23.1 s |
| `inequalities_on_a_number_line` | 1,086 | 496 | 18,471 | 0.4691 | 0.0946 | 0.3659 | 0.1397 | 1.3 s |
| `writing_proportions` | 2,807 | 696 | 34,987 | 0.2516 | 0.0321 | 0.2625 | 0.1790 | 1.5 s |

A useful sanity check: `addition_1` predicts P(correct) = 0.9613 from its prior, against the
0.964 accuracy measured directly from the log. The filter behaves too — five correct answers
carry `writing_proportions` from 0.2516 to 0.9920, five wrong ones to 0.0426.

`addition_1` fits a guess of 0.58, which is high. With a prior of 0.98 almost every learner
is already a master, so there is little unmastered behaviour left for the guess parameter to
be identified from. That is the known weak identifiability of BKT on near-ceiling components
rather than a defect, and it is exactly why the degeneracy check exists. Worth revisiting
when the AUC is measured.

**These are toolchain results, not evaluation results.** No held-out prediction has been
made and no AUC computed.

The EduData mirror at `base.ustc.edu.cn` holds the same archive
(`junyi.rar`, 1,295,551,222 bytes) and is reachable, but measured at 84–99 KB/s, roughly
four hours. Measured against controls at 583 KB/s (GitHub) and 1,010 KB/s (PyPI), so the
connection is not the limit — that mirror is. DataShop is also the correct provenance to
cite, so it is preferred on both grounds.

Extraction needs a RAR reader. WSL has none and `sudo` requires a password, but Windows has
both WinRAR and `bsdtar` (libarchive 3.8.1), so no install is needed.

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

## Development environment, measured 2026-07-28

The working copy now lives inside the WSL filesystem rather than on `/mnt/c`. Same commit,
same machine, Python 3.11.15, steady state after a warm-up run:

| | Source and venv on WSL fs | Source on `/mnt/c`, venv on WSL fs | Both on `/mnt/c` |
|---|---|---|---|
| `uv sync --frozen` | 6.9 s | ~15 s | 363 s |
| `mypy --strict` cold | 54 s | 134 s | 274 s |
| `mypy --strict` warm | 0.7–1.9 s | 16.9–46.5 s | 38 s |
| `pytest` | 3.9 s | 6.5–7.3 s | 105 s |

The warm `mypy` figure decides it — that command runs on every commit through the hook. The
3.9 s `pytest` also matches the 3.62 s CI reports, so local behaviour now tracks the
environment that produces the authoritative numbers. Full reasoning in ADR-0004.

The pre-commit hooks are installed and were verified by deliberately introducing a type
error: `mypy --strict` failed the hook and the commit was rejected, with `HEAD` unmoved.
That is the check that matters, since the hooks had previously only ever been run by hand.

## Decisions taken

- **Feature-sliced backend, not layer-first** — ADR-0001
- **One Python process for API and mastery engine**, rather than a Nest API with a Python ML sidecar — ADR-0002
- **Backend runs on Linux, on Python 3.11**, with a startup guard that refuses a pure-Python `pyBKT` build, plus a parameter-recovery test — ADR-0003. The interpreter pin is a correctness requirement: compiled `pyBKT` wheels stop at cp311. Decided with Prince on 2026-07-28 after a Linux install on 3.12 still resolved to the broken wheel. Building the sdist on 3.12 was considered and rejected — it needs a C++ toolchain everywhere and swaps a published artifact for a locally compiled one.
- **Junyi release: the 2015 Chang et al. dataset**, not the 2020 Online Learning Activity dataset. Decided with Prince on 2026-07-28. It ships an explicit exercise-relationship file, so the prerequisite DAG comes largely from the data rather than from derivation, which is the right risk profile for a one-month build. Phase 1 ingests this release.
- **`scikit-learn` pinned below 1.8.** 1.9.0 makes `pyBKT` unimportable: `pyBKT/util/metrics.py` probes sklearn metrics with plain Python lists at import time and `log_loss` now requires a `.dtype`. 1.5.2, 1.6.1, 1.7.2 verified to import.
- **`numpy` pinned to 1.26.4.** The pyBKT manylinux wheels date from 2023 and were built against the NumPy 1.x ABI. Now partially validated: 1.26.4 works against the cp311 compiled wheel.
- **mypy runs `--strict` but without `disallow_any_explicit` and `disallow_any_unimported`.** Both are beyond `--strict` and fight libraries that ship no stubs rather than catching real defects. The charter requires `mypy --strict`, which is met exactly.
- **Postgres on host port 5433**, so a locally installed Postgres does not conflict.
- **Working copy inside the WSL filesystem**, edited over VS Code Remote-WSL, with git run from WSL — ADR-0004. Decided with Prince on 2026-07-28 on the measurements above. Keeping it on `/mnt/c` and keeping a second Windows copy were both considered and rejected; the second especially, since two working copies is how the tree was clobbered earlier the same day.

## Open questions for Prince

1. **`junyi_ProblemLog_original.csv` for Phase 2.** The exercise table and both annotation
   files are here, but the problem log is not, and BKT cannot be fitted without it. It is the
   large one (~2.6 GB decompressed) and comes from the same DataShop dataset.
2. **Should the graph statistics be written to a versioned artifact?** They are currently
   reproducible from a documented command plus the source checksum, which satisfies the
   spirit of charter section 3, but they are not written to `evaluation/results/` because
   that directory belongs to Phase 9. Worth deciding whether structural statistics count as
   results that need artifacts, or only model metrics do.

## Known issues / debt

- `pyBKT` 1.4.2 cannot be installed by `uv`: its sdist metadata declares version 1.4.1 while the filename claims 1.4.2, and it publishes no wheels at all. Pinned to 1.4.1.
- The checkout lives in the WSL virtual disk, which is less visible than a Windows folder and would be lost if the distribution were reset. `origin` is the backup, so push at the end of every working session rather than at the end of a phase.
- `docker-credential-desktop.exe` is not on PATH. Docker Desktop was installed through WinGet, which links only `docker.exe` and `dockerd.exe`, so `docker compose pull` fails with a credentials error until `%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin` is prepended. Adding it to the user PATH permanently is a machine change, left for Prince.
- CI pins `uv` 0.11.32; the WSL host has 0.11.33. Harmless for a `--frozen` sync, but worth keeping aligned.
- The `knowledge_graph` slice has no `router.py`. HTTP exposure arrives in Phase 6; the slice is driven by `cli.py` until then.
- `structlog` runs on its defaults — no logging configuration module exists yet. Adequate for a CLI, but the API will need explicit configuration in `platform/` at Phase 6.
- The workflow's triggers are `push` to `main` and `pull_request`, so pushing a feature branch fires neither. CI first runs when the pull request is opened. Worth knowing before assuming a branch push has been checked.
- The interpreter is pinned to the 3.11 series, not to an exact patch. `uv` resolved 3.11.15 here. Add a `.python-version` if patch-level drift between machines ever matters for a result.
- Slice import boundaries from ADR-0001 are conventions checked by review. If they start slipping, add `import-linter`. Not worth the setup cost with one slice.

## Next 3 actions

1. **Phase 4 — diagnostic probes.** Select and serve a probe at each visited component, feed
   the response into the posterior, and decide continue-or-halt. This is what replaces the
   population priors that currently dominate cold-start traces with evidence about a person,
   and the `pooled` markers already carried in each trace step mark where it matters most.
   Junyi ships no item bank, so how a probe is represented and where its items come from is
   the first design question.
2. **Phase 5 — Concept Bank.** Persist confirmed masteries per learner and seed `P(L0)` from
   them on return, plus the signed JSON export/import mock.
3. **Phase 6 — HTTP API**, at which point `structlog` needs real configuration in `platform/`
   and the slices get their thin routers.

Standing constraint: feature freeze is 27 August, and Phases 7 through 10 (frontend, CBC
bootstrapping, evaluation harness, thesis artifacts) all sit after this point. Phase 9 must
not be sacrificed.
