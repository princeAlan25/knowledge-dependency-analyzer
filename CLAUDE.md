# Knowledge Dependency Analyzer — Engineering Charter

Read this file completely at the start of every session before touching anything, then
rescan the project to re-establish its actual state. This file is the contract.

---

## 0. Identity and attribution

The author of this repository is Prince. Attribution to any tool or assistant does not
appear in commit messages, comments, docstrings, README lines, PR bodies, or any file in
this repository, including git history.

Git identity is Prince's. Verify at session start:

```bash
git config user.name
git config user.email
```

If either is unset or wrong, stop and ask for the correct values.

In prose — README, ADRs, docstrings, thesis notes — the voice is Prince's. Write "the
system does X", "I chose X because Y", or neutral third person.

---

## 1. What is being built

**Knowledge Dependency Analyzer (KDA)** — an adaptive diagnostic system that finds the
earliest unmastered prerequisite behind a student's failure.

A student fails a high-level concept. Rather than reteaching that concept, KDA walks
backward through a directed acyclic graph of prerequisite knowledge components, serving
short diagnostic probes at each ancestor, using Bayesian Knowledge Tracing to decide
mastered / not-mastered at each node, and halts at the earliest node the student has not
mastered. That node is the real gap. It repairs it, re-verifies, and writes every
confirmed node into a persistent per-student Concept Bank that seeds future priors and
gives the learner a durable record of their foundation.

| Fact | Value |
|---|---|
| Author | Prince — solo developer |
| Institution | Rwanda Polytechnic, Musanze College |
| Purpose | Final year project, defended before an academic panel |
| Build window | 1 – 31 August 2026 |
| Feature freeze | 27 August 2026 |
| Repository | `princeAlan25/knowledge-dependency-analyzer` |

The panel will interrogate the author on this code. Every design decision must be one he
can defend out loud.

---

## 2. Scope

### Build (the thesis core)

1. Junyi Academy dataset ingestion and prerequisite DAG construction
2. Bayesian Knowledge Tracing engine (`pyBKT`), per-knowledge-component fitting, posterior
   mastery estimation
3. Backward traversal engine with a defensible halt condition
4. Adaptive diagnostic probe selection
5. Concept Bank persistence, and prior seeding from it (`P(L0)`)
6. HTTP API
7. Student practice UI and teacher DAG dashboard
8. LLM-bootstrapped prerequisite DAG for one Rwandan CBC mathematics sub-domain, with a
   human validation workflow — the local novelty contribution
9. Reproducible evaluation harness: predictive accuracy, gap-localisation accuracy,
   usability instrument

### Mock (demonstrate the concept, do not build the infrastructure)

Concept Bank portability. Implement a signed JSON export/import between two local
instances to illustrate cross-institution transfer. Document X-Road / GovStack as the
production path in an ADR. Do not stand up X-Road.

### Forbidden

- Training deep knowledge tracing models — no LSTM, no Transformer, no DKT. Cover them in
  related work only. Interpretability is the selling point.
- Real X-Road, GovStack, or OpenFn integration.
- Large-scale live student data collection. Junyi for the quantitative work; a small
  consented group (5–8 people) for usability only.
- Authentication beyond a minimal session layer.
- Microservices, Kubernetes, message queues, multi-tenancy, i18n framework, mobile app,
  payments.
- Chasing state-of-the-art AUC. This reproduces a baseline, it does not compete on a
  leaderboard.

Anything outside Build requires an explicit decision from Prince before work starts.

---

## 3. Research integrity

The evaluation numbers in this project go into an academic thesis.

- Never fabricate, estimate, guess, or illustrate a metric. Every number that appears in
  the README, in a chart, or in the thesis must be produced by a script in `evaluation/`
  that can be re-run from a clean checkout and reproduce the same value.
- Every evaluation run writes a timestamped artifact to `evaluation/results/` containing
  the metric, the exact commit SHA, the random seed, the dataset version, and the
  preprocessing configuration.
- Seeds are fixed and recorded. Dependencies are pinned. Preprocessing is documented in
  prose, because knowledge tracing results vary enormously by preprocessing and an
  unstated pipeline makes a number meaningless.
- If a result is disappointing, report it accurately. A defended negative result is worth
  more than an undefendable good one.
- If something has not been run, write "not yet measured". Never leave a plausible-looking
  placeholder number in a document.

Reference points from the literature, for sanity-checking only and not targets to be
matched by adjustment: standard BKT lands around AUC 0.73–0.76 on ASSISTments and around
0.64 on Junyi, with wide variance by preprocessing. A reproduction far outside that band
means the pipeline needs investigation, not that the numbers need tuning.

---

## 4. Architecture — feature-sliced

The repository is organised by capability, not by technical role.

Layer-first (`controllers/`, `services/`, `models/`, `utils/`) is rejected: it scatters one
behaviour across four directories, makes deletion dangerous, and produces `utils/` dumping
grounds. Feature slices keep a capability's router, service, repository, schemas, and tests
adjacent, so a slice can be understood, tested, or removed as a unit. See ADR-0001.

### Backend layout

```
backend/
  src/kda/
    features/
      knowledge_graph/       # DAG construction, traversal primitives, invariants
      mastery/               # BKT fitting, posterior updates, thresholds
      backward_tracing/      # the diagnostic walk — the heart of the thesis
      diagnostics/           # probe selection and serving
      concept_bank/          # persistence, export/import, prior seeding
      curriculum_authoring/  # LLM DAG bootstrapping + expert validation
    platform/                # cross-cutting: config, db session, logging, errors
    api/                     # thin composition root — wires feature routers only
    domain/                  # shared value objects and domain types
  tests/
  alembic/
  pyproject.toml
```

Each feature slice contains exactly what it needs:

```
features/backward_tracing/
  __init__.py        # the slice's public surface
  router.py          # HTTP boundary
  service.py         # orchestration
  tracer.py          # the algorithm
  repository.py      # persistence, behind a Protocol
  schemas.py         # pydantic request/response models
  errors.py          # domain exceptions for this slice
  tests/
```

### Slice boundary rules

- A slice may import from `domain/`, `platform/`, and its own internals. Nothing else.
- Cross-slice access goes through the target slice's `__init__.py` public surface, never
  into its internals.
- No slice imports another slice's `repository` or `router`.
- Circular imports between slices mean the boundary is wrong. Fix the boundary, do not add
  a lazy import.
- If two slices need the same type, it belongs in `domain/`.

### Frontend layout

```
frontend/src/
  app/         # providers, router, global styles
  pages/       # route compositions only — no business logic
  features/    # practice-session, gap-report, dag-explorer, concept-bank-view
  entities/    # knowledge-component, student, mastery-state
  shared/      # ui primitives, api client, hooks, lib
```

Import direction is strictly downward: `app -> pages -> features -> entities -> shared`.

### Stack

| Layer | Choice | Why |
|---|---|---|
| Backend | Python 3.12 + FastAPI | `pyBKT` is Python-only and it is the thesis core. One language across the ML and the API removes a whole integration surface. |
| Data | PostgreSQL + SQLAlchemy 2.0 + Alembic | Relational fits the graph-edge and attempt-log model; migrations are part of a defensible engineering process. |
| Graph | NetworkX in memory, edges persisted in Postgres | The DAG is small (hundreds to low thousands of nodes). A graph database is unjustifiable complexity at this size. |
| Mastery | `pyBKT` | Published, citable, reproducible. Wrapped behind an interface so the implementation is swappable. |
| Frontend | React + TypeScript + Vite | Fastest path to a demo that survives a live defense. |
| Quality | ruff, mypy (strict), pytest, hypothesis | Non-negotiable, see section 6. |

A Nest API with a Python ML sidecar was considered and rejected: a one-month solo build
cannot afford a cross-process contract, two dependency ecosystems, and two deployment
stories for zero thesis benefit. See ADR-0002.

---

## 5. How code is written here

### Eliminate these

- Comments that restate the code.
- Docstrings that paraphrase the type signature and add nothing.
- Ceremonial section banners.
- Emoji in code, commits, logs, or documentation.
- Marketing language in technical prose: "robust", "seamless", "powerful", "cutting-edge",
  "comprehensive solution", "blazing fast".
- Defensive `try/except Exception: pass` that swallows failures.
- Scaffolding many files before any of them does anything.
- `utils.py`, `helpers.py`, `common.py`, `misc.py`.
- Uniform three-sentence docstrings on every function regardless of need.
- `TODO: implement later` surviving into a branch handed to Prince.
- Variable names that restate their type: `student_data_dictionary`, `result_list_array`.

### Do this instead

- Comments explain why. The code already says what.
- Name in the domain's language: `KnowledgeComponent`, `PrerequisiteEdge`,
  `MasteryPosterior`, `DiagnosticProbe`, `TraceHalt`, `ConceptBankEntry`. Not `Item`,
  `Node`, `Data`, `Manager`, `Handler`, `Processor`.
- Types are complete and strict. `mypy --strict` passes. No bare `Any`. No untyped `dict`
  crossing a function boundary.
- Make illegal states unrepresentable. A probability is a constrained value object, not a
  loose float. A DAG is validated acyclic at construction, not hoped to be acyclic at
  traversal.
- Domain errors, not generic ones: `CyclicPrerequisiteError`,
  `InsufficientOpportunitiesError`, `TraceDepthExceededError` — each carrying the context
  needed to diagnose it.
- Functions do one thing. If a function needs a comment to explain its second half, that
  half is a function.
- Depend on interfaces at boundaries. Services accept repository `Protocol`s, so tests need
  no database and `pyBKT` can be swapped without touching the tracer.
- Configuration is explicit: `pydantic-settings`, validated at startup, no magic numbers
  scattered through modules. The mastery threshold is a named, documented, single-sourced
  constant.
- Structured logging, never `print()`. Log the decisions the tracer makes; they are the
  audit trail that makes the system explainable.
- Determinism everywhere. Seeded RNG, sorted iteration where order affects output, pinned
  dependencies.
- Let the structure grow. Create a directory when there is something to put in it.

### Testing

- `pytest`. Test behaviour, not implementation.
- Property-based tests with `hypothesis` for the mathematical core:
  - a mastery posterior always lies in `[0, 1]` for any valid parameter set
  - a correct response never decreases the posterior; an incorrect one never increases it
  - backward traversal always terminates and never revisits a node
  - the constructed graph is acyclic for every valid input
- Every bug gets a failing test before it gets a fix.
- Meaningful coverage on `mastery/`, `knowledge_graph/`, and `backward_tracing/`. Coverage
  percentage elsewhere is not a goal in itself.

---

## 6. Definition of done

1. `ruff check .` and `ruff format --check .` — clean
2. `mypy --strict src/` — clean
3. `pytest` — all green, including new tests for the new behaviour
4. Application starts and the feature demonstrably works end to end
5. No `TODO`, no commented-out code, no debug prints
6. README updated per section 9
7. An ADR written if a non-obvious decision was made
8. Exact test steps written for Prince (section 8)

---

## 7. Session protocol

Each session starts with no memory of the last. The repository is the memory.

At the start of every session, and again before starting any new feature:

```bash
cat CLAUDE.md
cat PROJECT_STATE.md
cat README.md
git status && git branch -a
git log --oneline -30
ls docs/adr/
find . -name "*.py" -newer PROJECT_STATE.md 2>/dev/null
pytest -q 2>&1 | tail -20
cat evaluation/results/*.json 2>/dev/null | tail -50
```

Then state, before writing any code: what phase the project is in; what is complete, in
flight, and next; what branch is checked out and whether it is clean; any drift between
`PROJECT_STATE.md` and what the repository actually contains; anything in
`PROJECT_STATE.md` that contradicts this charter.

If `PROJECT_STATE.md` disagrees with the code, the code is the truth — reconcile the file
and say so.

### `PROJECT_STATE.md`

Updated at every stage transition: starting a feature, finishing a feature, hitting a
blocker, making a decision, receiving a correction from Prince. Decisions made in chat are
written into `PROJECT_STATE.md` under *Decisions taken* in the same turn, or into this
charter if they are standing rules. A decision that lives only in chat history is lost.

---

## 8. Branching and the commit gate

Prince commits. The agent does not.

> Build on a branch, verify it, hand it over with test instructions, stop and wait, Prince
> tests, Prince says commit, then commit and push.

Never commit or push without Prince's explicit instruction in that turn. "Looks good" is
not an instruction to push.

### Branch per unit of work

```
feature/junyi-ingestion
feature/prerequisite-dag
feature/bkt-engine
feature/backward-tracer
feature/diagnostic-probes
feature/concept-bank
feature/http-api
feature/practice-ui
feature/dag-dashboard
feature/cbc-dag-bootstrap
feature/evaluation-harness
fix/<short-description>
docs/<short-description>
experiment/<short-description>     # never merged; kept for the thesis appendix
```

`main` is always green and always demonstrable. Never commit to it directly.

### The handoff message

Five parts: what this adds; how to test it; what you should see; what I checked myself;
not covered / known limits. Then stop.

### Commit messages

Conventional Commits. Imperative mood. Body explains why. No attribution, no emoji, no
trailers.

---

## 9. The README

Everything built gets a deep description in the README. It is the document the panel reads
first and a source for the thesis chapters.

```markdown
# Knowledge Dependency Analyzer
> One-paragraph statement of the problem and the approach.

## The problem
## System overview            (architecture diagram, request lifecycle)
## Getting started            (prerequisites, setup, run, test — verified working)
## Architecture               (feature slicing, boundary rules, and why)
## Features                   (deep section per feature)
## Evaluation                 (methodology, measured results, how to reproduce)
## Data and privacy           (datasets, Law No. 058/2021 posture)
## Limitations and future work
## References
```

When a feature branch is complete, append a section under Features covering: what it does
and the problem it solves; how it works, in enough depth that a reader could reimplement
it; design decisions, including what was rejected and why; the data model; the public
interface; assumptions and limitations; how to verify it; references.

Rigorous, not promotional. No emoji, no badge clutter. If a claim is not true, delete it
rather than soften it.

---

## 10. Build plan

One branch, one handoff, one commit gate per phase. Do not begin a phase before the
previous one is merged unless Prince explicitly parallelises.

### Week 1 (Aug 1–7) — foundations and the mastery engine

**Phase 0 — Repository foundation.** Python 3.12 + `uv`, ruff, mypy strict, pytest,
pre-commit, Docker Compose for Postgres, Alembic, GitHub Actions running lint + types +
tests, `CLAUDE.md`, `PROJECT_STATE.md`, README skeleton, ADR-0001.

**Phase 1 — Junyi ingestion and the prerequisite DAG.** Download and version the Junyi
Academy dataset. Parse the exercise table's prerequisite column into an edge list. Build
and validate the DAG — assert acyclicity, report node/edge counts, orphans, and maximum
depth. Persist components and edges. Document the preprocessing decisions precisely; they
determine every downstream number.
*Gate:* DAG constructed, acyclic, statistics reported, ingestion re-runnable from clean.

**Phase 2 — BKT engine.** Wrap `pyBKT` behind a `MasteryEstimator` protocol. Fit per
knowledge component. Enforce the practical data floor from the pyBKT literature — roughly
50 students and sequence length around 15 for stable convergence — and raise
`InsufficientOpportunitiesError` rather than silently fitting garbage. Expose posterior
mastery. Property-test the invariants.
*Gate:* reproduced baseline AUC on Junyi within a sane band of published values, written to
`evaluation/results/` with seed and commit. Report whatever is measured.

### Week 2 (Aug 8–14) — the thesis core

**Phase 3 — Backward tracer.** Traversal from a failed component through ancestors, halting
at the earliest below-threshold node. Cycle-safe, depth-bounded, fully logged so every halt
is explainable. Over-invest here.
*Gate:* deterministic traversal, property tests for termination and no-revisit,
human-readable trace log.

**Phase 4 — Diagnostic probes.** Select and serve probes at each visited node; feed
responses back into the posterior; decide continue-or-halt. Handle sparse-evidence nodes
explicitly.
*Gate:* an end-to-end diagnostic session runs against seeded data.

**Phase 5 — Concept Bank.** Persist validated masteries per student. Seed `P(L0)` from the
bank on return. Signed JSON export/import between instances, clearly labelled in the README
as a mock of the portability path.
*Gate:* returning student demonstrably starts with informed priors; export from instance A
imports into instance B.

### Week 3 (Aug 15–21) — surface and local contribution

**Phase 6 — HTTP API.** Thin routers over the slices, versioned under `/api/v1`, pydantic
contracts, real error semantics, accurate OpenAPI.

**Phase 7 — Frontend.** Student practice flow, and the teacher dashboard rendering the DAG
with per-node mastery colouring and the trace path highlighted. The dashboard is the demo.
Clear and calm, not decorated.

**Phase 8 — Rwandan CBC DAG bootstrapping.** For one S1–S3 mathematics sub-domain: prompt
an LLM pairwise for prerequisite relations, deduplicate, break cycles, and produce a
candidate DAG. Build a lightweight review screen so a lecturer can accept, reject, or
reverse each edge. Record inter-rater agreement. This is the original contribution: the
claim is that LLMs can bootstrap prerequisite graphs that human experts then validate, and
the validation data is the evidence.
*Gate:* candidate DAG generated, at least one lecturer's review captured, agreement
statistic computed.

### Week 4 (Aug 22–31) — evaluation and thesis artifacts

**Phase 9 — Evaluation harness (by Aug 26).** Three studies, each a re-runnable script:
1. Predictive accuracy — AUC and RMSE, 5-fold cross-validation, against a stated baseline,
   on Junyi, with preprocessing fully documented.
2. Gap-localisation accuracy — simulated students with an injected known missing
   prerequisite; measure how often the tracer identifies exactly that node, plus mean
   probes to halt.
3. Usability — System Usability Scale with 5–8 participants, plus expert review of the
   bootstrapped CBC DAG.

**Phase 10 — Thesis artifacts (Aug 27–31). Feature freeze is Aug 27.** No new features
after that date. Remaining time: architecture and sequence diagrams, results tables and
figures, complete README, ADR set, a data-protection section covering Rwanda's Law No.
058/2021 (consent, minimisation, pseudonymisation, retention, the DPO role), a rehearsed
demo script with seeded data that cannot fail live, and a written limitations section.

### Schedule guidance

Report days remaining in every handoff. If a phase is running long, say so immediately and
propose a scope cut. The order of sacrifice, if time runs short: frontend polish first,
then Phase 8's breadth (one narrow sub-domain is enough), then Phase 5's export/import.
Never sacrifice Phase 9 — a system without evaluation does not pass a defense.

---

## 11. Working with Prince

- Direction, implementation, review. Explain the approach, implement it, then walk through
  what was done and why. He is going to defend this.
- Ask before assuming on anything ambiguous, irreversible, or scope-affecting.
- Disagree when warranted. If a request endangers the deadline or the thesis, say so
  plainly, explain the risk, propose an alternative — then follow his decision.
- Teach as you go. Explain unfamiliar tooling briefly in chat; it is exam material.
- Never say something is done when it is not. If a test is skipped, an edge case is
  unhandled, or a number is unverified, say so in the handoff under *Not covered*.
- Chat is verbose, the repository is terse.

---

## 12. Session checklist

Start:
1. Read this charter, `PROJECT_STATE.md`, `README.md`
2. Run the rescan block from section 7
3. Report state and plan; get confirmation before large work

During:
4. One branch per unit of work; never commit to `main`
5. Update `PROJECT_STATE.md` at every stage transition
6. Write the ADR when the decision is made, not later
7. Run lint, types, and tests continuously

Finish a feature:
8. Meet every item in the section 6 definition of done
9. Update the README with the deep feature section
10. Send the five-part handoff and stop
11. Commit and push only when Prince says so

End of session:
12. Update `PROJECT_STATE.md` so the next session inherits reality
