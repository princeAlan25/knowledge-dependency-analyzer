# Project State

**Last updated:** 2026-08-18  **Branch:** `feature/llm-proposer`  **Days to feature freeze (Aug 27):** 9  **Days to deadline (Aug 31):** 13

## Phase

Phases 0 through 6 complete and merged. Phase 7's teacher dashboard, Phase 8's whole pipeline
(sweep, refinement, persistence, review screen, agreement) and the evaluation screen are built
on `feature/llm-proposer`, not yet merged.

**What is built is not the same as what is measured.** Phase 8's gate is not met: the pipeline
runs and 170 candidate relations are stored, but the only verdicts on them are **18 test
verdicts entered during development** — under the names `Dr Uwase` (5), `prince` (6) and a
keyboard-mash `adfn akucakxucb` (7), all of them "accept". No lecturer has reviewed anything,
so there is no model-expert agreement figure and no inter-rater figure. Those 18 rows are
currently counted in the agreement statistic and should be cleared before any real review
begins, or the first genuine verdict lands on top of noise. That is the single outstanding
item on the critical path, and it is not something the agent can close.

Remaining: Phase 7's student practice flow, Phase 8's lecturer review (the gate above), Phase
9's study 3 (usability), Phase 10 (thesis artifacts).

The plan had Phase 6 landing around 15 August. It landed on the 1st.

Current state of the tree: `ruff` and `mypy --strict` clean repo-wide, `lint-imports` clean,
migrations reversible. Test count is recorded in the section for the work that changed it
rather than here, where it goes stale silently.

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

`feature/llm-proposer`, pushed and awaiting Prince's PR. Carries Phase 8 end to end, the
dashboard redesign, the learner profile, and the evaluation screen.

The sections below record each phase as it landed, newest first. They are a log rather than a
plan; the plan is *Next 3 actions* at the end.

## Baselines for study 2, 2026-08-18

Prince asked for seven claims to be in the system: better root-cause localisation, lower
diagnostic burden, teacher time savings, improved learning outcomes, high teacher agreement,
strong usability, multiple curriculum domains. Four of those are results rather than features
and cannot be added to a codebase at all. This phase built what makes the first two answerable
and recorded, under *Decisions taken*, what was said about the rest.

**The gap the audit found.** Study 2 had no comparator. It reported that the tracer localises
the injected gap exactly 13.5% of the time and nothing to read that against, so no claim of the
form "better than" was available in either direction.

Five strategies now diagnose the same learners through the same code path, with the estimator,
threshold and budget held fixed so that only the search differs. `LocalisationStudy` takes a
strategy rather than constructing a tracer, and the tracer is one of the five rather than a
special case. The tracer's own figures are byte-identical before and after that refactor,
checked against the committed artifact at `bdb2942`.

**Measured**, budget 160, threshold 0.95, 200 learners:

| Strategy | Exact | 95% CI | Probes | Concepts assessed |
|---|---|---|---|---|
| Reteach the failed component | 0.000 | [0.000, 0.019] | 0.0 | 0.0 |
| Random prerequisite | 0.015 | [0.005, 0.043] | 0.0 | 0.0 |
| Deepest prerequisite | 0.050 | [0.027, 0.090] | 0.0 | 0.0 |
| Assess every prerequisite | 0.090 | [0.058, 0.138] | 146.5 | 90.5 |
| Backward tracer | 0.135 | [0.094, 0.189] | 44.6 | 9.7 |

**Decisions taken**

- **Burden is the claim that survives, not accuracy.** The tracer matches exhaustive assessment
  on accuracy - the intervals overlap across most of their range and 200 trials cannot separate
  them - while asking 70% fewer questions and touching 89% fewer concepts. That is a defensible
  sentence. "Substantially better localisation" is defensible only against the strategies that
  ask nothing, and must name them when it is used.
- **The absolute figure stays in the headline.** One diagnosis in seven is exact. The comparison
  explains that this is nine times chance; it does not make it high, and the README says so in
  the same paragraph rather than a later one.
- **Reteaching the failed component scores zero by construction and is labelled as such**, in
  the code, in its test and in the README. The study injects the gap at an ancestor, so the
  strategy cannot be right. Reporting its 0% as a measured defeat would be a straw man.
- **Baselines are restricted to the same concepts the gap could have been injected at.** A
  baseline allowed to name anything would be beaten by a technicality rather than by the walk.
- **Baselines run at the reference threshold only.** Three of them are invariant to threshold
  and budget by construction, so sweeping them would fill the artifact with identical rows.
- **Four of the seven claims were declined rather than built.** Improvement in learning outcomes
  needs a randomised trial with a control group over weeks, which is outside the charter's scope
  and outside the calendar; it belongs in *Limitations and future work* as the study the design
  implies. Teacher time savings needs a controlled study with time-on-task in both conditions.
  Teacher agreement is Phase 8's gate and needs the lecturer. Usability needs participants. None
  of these can be produced by writing code, and a plausible-looking number for any of them would
  be fabrication under section 3 of the charter.
- **Multiple curriculum domains was deferred, not refused.** `curriculum_authoring` is already
  parameterised by sub-domain, so a second is a concept list and a pipeline run. It was left
  because the first domain has no expert review yet, and a second unvalidated DAG adds breadth
  without adding evidence.

18 tests for the strategies, covering the fairness properties rather than only the arithmetic:
that no baseline may name a concept outside the permitted set, that the random draw is stable
across runs and independent of budget, and that exhaustive assessment never asks fewer questions
than the walk.

## The provenance stamp, 2026-08-12

Study 2's two artifacts had carried `-dirty` commits since 2 August, meaning neither could be
reproduced from the SHA it named. Re-running them from a clean tree found the cause, and it was
not the one recorded at the time.

**Configuration A reproduced exactly.** All thirty threshold-and-budget points came back
identical — same hits, same mean probes, same mean concepts visited, to every decimal recorded.
The traversal and halt condition had not moved since the original run despite eleven commits in
between, which is what a seeded pipeline is supposed to do and had not until now been shown.

**Configuration B came back dirty again, and that was the real defect.** The stamp asked
`git status --porcelain`, which counts untracked files. Configuration A had just written its
artifact into `evaluation/results/`, so by the time B started, the tree carried a file A had
created — and B was recorded as unreproducible on the strength of its predecessor's output.
Any two studies run back to back hit this; the second is always marked. The original 2 August
runs were dirty for a different and legitimate reason on top of this one: the study script
itself was untracked at the time, which is why `evaluation/gap_localisation.py` appears in the
history as 376 added lines and no deleted ones.

**Decisions taken**

- **The stamp describes a run's inputs, not its outputs.** The dirtiness check now excludes
  `evaluation/results/` by git pathspec. A file a run produced cannot have changed the code
  that produced it, so counting it as a modification states something false. Everything else
  still counts, including untracked source, which is the case that made the first runs dirty.
- **Silence from git is not cleanliness.** If `git status` cannot be run at all, the commit is
  marked dirty rather than clean. The old code treated an unanswerable tree as a verified one.
  For the same reason `unknown` now reads as not reproducible on the evaluation screen; it
  previously read as reproducible, because the test was only for the `-dirty` suffix.
- **The logic moved into `kda/platform/provenance.py`.** It had been copied verbatim into both
  runners, so the bug existed twice. `evaluation/` is outside mypy's packages and pytest's
  testpaths, so nothing there is type-checked or tested; the package is where the tooling
  reaches, and the runners already put `backend/src` on the path to import study logic.
- **`evaluation_results` restates the rule rather than importing it.** Its import contract bars
  the whole `kda.platform` package, because an import from there is how live application state
  would reach a screen that must only show what the artifacts say. `provenance` is a pure
  predicate and would have been harmless, but a blanket ban needs no case-by-case judgement and
  one duplicated comparison is the cheaper side of that trade. The contract was left alone.

**446 backend passed** (up from 435: ten for the stamp, one for `unknown`), 11 contracts kept,
`ruff` and `mypy --strict` clean over both the package and the runners — the runners are linted
for the first time here.

**Both configurations now have reproducible twins.** B was re-run at `be2aea7` once the fix was
committed and reproduced its 2 August artifact exactly as A had: 2, 11, 15 and 16 exact
localisations of 200 at budgets 20, 80, 160 and 320, with mean probes and mean concepts visited
identical to three decimals. The fix was also confirmed on the real repository rather than only
in a fixture — with B's fresh artifact sitting untracked, the old logic stamps the next run
dirty and the new one does not.

The four artifacts are kept side by side deliberately. Two record runs that genuinely could not
be reproduced from the SHA they name, and two reproduce them from a SHA that can. Deleting the
originals would remove the evidence that the reproduction happened.

## The learner workspace, 2026-08-08

`#/learner` rebuilt as a tabbed workspace: several learners held open at once, each with
everything recorded about them in one place. Modelled on the clinical-dashboard pattern Prince
supplied, mapped panel by panel onto data the system actually holds. **411 backend passed, 104
frontend passed**, 10 contracts kept.

**Decisions taken**

- **Tabs, with the open set persisted.** A teacher works through a group; a single-selection
  screen makes that a repeated search, and losing the set on a reload is why people keep
  spreadsheets.
- **Rail, then summary, then detail.** The screen is scanned, not read: identity is fixed on the
  left, four figures lead, the trend follows, tables last.
- **The 95% line is drawn on every concept bar**, so concepts are read against the same decision
  rather than against each other.
- **The trend shows the mean and the concepts behind it.** A mean holding steady while one
  concept climbs and another falls looks like nothing happening; the faint per-concept lines
  are what prevent that reading.
- **One session is not a trend**, and the chart says so rather than drawing a line through a
  single point.
- **No invented structure.** No attendance, behaviour, grade average or timetable - none exist
  in the data, and empty scaffolding would imply tracking the system does not do.
- **`LearnerPage` deleted.** The workspace subsumes it; two competing learner screens would be
  dead code.

**A bug this found**

The API tests were passing only because Postgres happened to be up. `reserved_codes` and
`known_components` were passed to the learners router as plain function references rather than
through `Depends`, so `dependency_overrides` never applied - the tests had been exercising the
real 835-concept graph all along, and failed the moment the database stopped. Both now resolve
through `Depends`; the router's 79 tests pass with the database down.

**And a third counterexample from hypothesis**

The mark-bounds property broke again at guess 0.001, inside the floor set the day before.
Rather than raise the floor until it passed, the strategy is now pinned to the measured band -
guess 0.0059, slip 0.0081, learns 0.004, the observed minimums across the 527 fits - and the two
orderings are no longer described as bounds anywhere. They are two concrete scenarios whose
disagreement is a *lower* bound on the ambiguity, which is the safe direction: the interface may
understate how little a mark settles and will not overstate it. The schema field descriptions
were wrong until this pass, since the code takes min and max and the lower is not always the
correct-first ordering.

## The input screens redesigned, 2026-08-07

Both entry screens rebuilt. The existing token system was applied rather than extended - no new
hues, because the categorical palette is CVD-validated and adding one would break that. The work
went into information design instead. **411 backend passed, 98 frontend passed.**

**Decisions taken**

- **The privacy claim is shown, not asserted.** The enrol form is paired with a live record card
  that fills in as you type, listing what is stored and, beneath it, the six fields that are not
  - struck through and named. By the time someone presses Add they have watched the whole record
  being built and can see there is no room in it for a name.
- **Recording is a numbered flow, not a page of forms.** The steps are genuinely ordered: you
  cannot record for nobody, and cannot diagnose from nothing. The numbers encode that dependency
  rather than decorating it, and steps that are not yet reachable are dimmed.
- **A sticky context bar holds who you are recording for**, because the one thing that must never
  be in doubt while typing twenty answers is whose they are.
- **Keyboard-first answer entry.** `R` and `W` mark the concept last touched, so a teacher
  reading off a worksheet keeps their eyes on the paper.
- **`MarkRangeGauge`**: the range drawn on a track against the threshold. Single hue, no legend,
  the threshold dashed in ink as a reference rule; status is carried by the surrounding chip and
  stripe so the chart's colour never says "problem" on its own.

**A contradiction the live check caught**

The gauge originally captioned itself from one fact - whether the range crosses the mastery
line. Checking it against real data showed 3 of 8 spans 12% to 94%: it never reaches the
threshold, so the caption read "enough to place the learner" directly beneath a chip reading
"Cannot settle it". Two opposite statements on one screen. Crossing the line and being narrow
enough to be useful are different questions; the caption now answers both, and a test covers the
case that exposed it.

## Marks, 2026-08-07

Teachers write "8 out of 10", not ten right/wrong taps, so `#/record` now takes a mark. Table
`learner_mark`, column `learner_attempt.order_observed`, migration `c7e2d4a91f36`, verified to
reverse and reapply. **411 backend passed, 91 frontend passed**, 10 contracts kept.

**The finding that shaped the design.** A mark records how many answers were right and never
the order, and BKT weighs later answers more heavily than earlier ones. Measured on this
system's own fitted parameters, a mark of 5 of 10 on `simplifying_radicals` is consistent with a
posterior anywhere from **16.3% to 90.2%**; 3 of 8 on `multiplying_radicals` spans **11.6% to
93.8%**. A middling mark cannot settle mastery at all. A high mark can — 8 of 10 spans 99.7% to
99.8%, because it reaches the ceiling whichever way the answers fell.

**Decisions taken**

- **Check before saving, not after.** A dry run returns the range; when the spread exceeds a
  third of the scale the screen says the mark cannot settle it and offers answer-by-answer entry
  instead. A warning after the write would be too late to act on.
- **Derived outcomes spread the right answers evenly**, assuming neither decline nor
  improvement. Bunching at either end is the most optimistic or most pessimistic reading, and
  picking one would commit the system silently.
- **Derived attempts carry `order_observed = false`**, so a sequence nobody witnessed can never
  later be mistaken for one that was.
- **The mark is kept as written beside the derived answers.** 7 of 10 and 14 of 20 expand
  differently and would read identically if recovered from the attempts.

**Two claims a property test disproved**

- An earlier version asserted correct-answers-first always gives the lowest posterior.
  `hypothesis` found the exception within sixty examples: at guess and slip near zero an answer
  becomes conclusive, a contradicting observation is impossible under the model and freezes the
  posterior, and the order reverses. The production code had that assumption baked in and would
  have labelled such a concept's bounds backwards. It now takes min and max of the two.
- A second version asserted the bunched pair brackets every interleaving universally. It does
  not, at near-zero rates. The property test is now bounded to the band real fits occupy: across
  527 fitted components the smallest guess is 0.0059 and the smallest slip 0.0081, so the tested
  band strictly contains the operating one. Stated as a measured restriction rather than a
  proof.

## The learner register and recorded attempts, 2026-08-07

Until now a real learner could not enter the system. The only learners were the dataset's and
the only evidence was the Junyi problem log. `#/enrol` registers one; `#/record` takes the
answers a teacher observed and runs a diagnosis from them.

New slice `features/learners`, two tables (`learner`, `learner_attempt`), migration
`b3f81a9c47d2` written by hand and verified to reverse and reapply. 44 new backend tests and 5
new frontend tests; **388 backend passed, 88 frontend passed**, 10 import contracts kept.

**Decisions taken**

- **No personal data, and no field for it.** A learner is a code, a year group and a class
  label. No name, no date of birth, no school, no contact — absent rather than optional. A test
  asserts the field set so one cannot be added without a deliberate decision. Prince chose this
  over a full profile when asked; it is the Law No. 058/2021 minimisation posture the thesis
  will have to defend, and it means a learner's record can go on a projector.
- **Teacher-recorded outcomes, not an item bank.** Junyi ships no question text and no answer
  keys, so a registered learner had nothing to be asked. Rather than author an item bank, the
  teacher asks their own questions and records right/wrong per concept. Prince chose this over
  building the student practice screen. It plugs into the existing `ReplayProbeSource`, so there
  is no second code path.
- **Attempts are append-only and ordinals continue across sittings.** A correction is a further
  attempt, never an edit. An ordinal that restarted per session would let the replay re-serve
  consumed evidence: arithmetically fine, inputs no longer independent.
- **A code the dataset already answers to is refused.** Registering `131169` would merge a real
  child's record with a Junyi learner's and nothing would raise.
- **A diagnosis reports whether its gap rested on evidence.** Where nothing was recorded at the
  halting concept, the posterior shown is the population prior. Measured on a real run: 16 of 17
  concepts visited had nothing recorded, and the walk halted on one of them. `gap_rested_on_
  evidence` and `unevidenced` are on the response and warned about on screen.

**Bugs found while building it**

- **A concept outside the graph gave a 500 with a database traceback**, the foreign key being
  the only check. Now validated before the write, and the whole sitting is refused rather than
  partially accepted — partial acceptance would double the evidence a retype produced.
- **`lint-imports` caught my own test importing `api/errors`**, violating "nothing below a
  composition root imports one". The contract was right; the HTTP status mapping moved to
  `api/tests` where that layer owns it, and the slice test asserts the exception instead.

**Not built.** Interactive probing of a student on screen — the teacher still asks the questions
themselves. That remains Phase 7's student practice flow and still needs an item bank.

## The evaluation screen, 2026-08-06

`#/evaluation` serves what is in `evaluation/results/`, so the measured results can be read
without opening a JSON file and so no figure travels without the run that produced it.

New slice `features/evaluation_results`: `artifacts.py` reads the directory, `schemas.py` gives
each study a typed shape, `service.py` assembles the response, `router.py` exposes
`GET /api/v1/evaluation/studies`. It touches no database — the screen works with Postgres down,
which also means the results survive a demo whose container will not start. 17 new backend
tests, 20 new frontend tests; 318 backend passed, 83 frontend passed.

**Decisions taken**

- **The screen computes nothing.** Every figure is a field in an artifact. A screen that
  recalculated a metric could disagree with the file behind it, and then neither would be
  trustworthy. Metrics an artifact does not contain are absent, never defaulted — the earlier
  gap sweep recorded verdict counts and the later one recorded the gap's fitted parameters, and
  neither is zero-filled for the other, because a zero reads as a measurement.
- **No run button.** A study is a long seeded job whose configuration is part of its own
  record; one started from a browser would produce a number with nothing behind it.
- **Every artifact is shown, not the newest per study.** The two gap-localisation runs answer
  different questions — one sweeps the threshold, the other sweeps the probe budget more deeply
  — and reducing the study to its most recent file would silently discard the other.
- **`-dirty` is surfaced on the face of the result.** Both gap-localisation artifacts on disk
  carry it, so neither is reproducible from the SHA it names. Re-running both from a clean tree
  before the thesis quotes them is now a tracked item under *Known issues*.
- **Small multiples, not an emphasis chart, for the threshold sweep.** The palette validator
  failed the muted-context colour on the chroma floor, which is the check saying grey cannot
  carry identity: four grey lines would be indistinguishable. One panel per threshold gives each
  panel a single series and needs no legend at all.
- **Usability is named as unmeasured rather than omitted.** Two studies of three on a page reads
  as though the third does not exist.

**Also corrected here.** The README listed the Phase 8 review screen under *Not yet built* while
documenting it as built forty lines earlier. The code is the truth; the stale line is gone.

## Phase 8 — the first real candidate DAG, 2026-08-03

The sweep ran. **650 ordered pairs asked, 649 answered** (coverage 0.998), one unreadable and
left unanswered rather than guessed. Through OmniRoute on the Windows host at `auto/cheap`,
temperature 0, prompt `pairwise-v1`. Record:
`docs/curriculum/linear-equations-proposals.jsonl`.

| | |
|---|---|
| Asserted prerequisite | 173 |
| Declined unrelated | 476 |
| Edges after refinement | 170 over 26 concepts, max depth 12 |
| Contradictions | 2 |
| Cycles broken | 1 |
| Attributed to `command-a-reasoning-08-2025` | 648 of 649 |

**Only 3 removals from 173 assertions.** The model judged each pair in isolation with no view
of the graph, and produced something almost acyclic unaided. That is the most interesting
number the phase has produced and it is a measurement, not an impression.

The provenance worry was smaller than feared: 1 of 649 responses did not report a model, so
that one records the alias `auto/cheap`. The thesis should say 648 of 649 are attributable
rather than claiming all of them are.

### Two errors already visible, before any expert has looked

Flagged here because they are the argument for the review step rather than against the method.

- `checking_a_solution_by_substitution` is proposed as prerequisite to **14** concepts,
  including `linear_function`, `x_intercept` and `y_intercept`. A general skill treated as
  preceding everything, which is backwards.
- One contradiction is `steepness_of_a_linear_function` before `linear_function`, asserted at
  confidence **1.0**. Maximally confident and, on the face of it, wrong.

### Still outstanding for the phase gate

The candidate is imported and reviewable at `#/review`. What the gate needs is a lecturer's
verdicts and an agreement statistic, and **no expert has reviewed anything**. 170 relations is
a real afternoon; asking for a subset and letting coverage report it honestly is better than
pressing for all of them.

## Phase 8 (part three) — the model adapter, 2026-08-02

Branch `feature/llm-proposer`. Prince chose **OmniRoute**, and I was wrong to read that as
OpenRouter — it is a real product, and the assumption was flagged rather than acted on
silently, which is the only reason it cost nothing. Looked up and corrected the same day.

OmniRoute is a self-hosted, MIT-licensed gateway fronting many providers behind one
OpenAI-compatible endpoint, on `http://localhost:20128/v1`, needing **no credentials by
default**. The adapter already spoke that API, so the correction was a default base URL and
two behaviour fixes:

- **An empty API key is now legitimate.** The first version refused to start without one,
  which was right for a hosted service and would have blocked Prince immediately.
- **The model that answers is recorded, not the one requested.** OmniRoute's `auto` aliases
  route across providers per call, so one sweep can be answered by several models. Recording
  the alias would have left the thesis unable to name what produced its result. Provenance now
  takes the model from the response, falling back to the requested name only when absent — so
  a sweep's proposals may legitimately carry different model names, and the write-up should
  report the distribution rather than one name.

`httpx` was already a dependency for the API test client, so this added none.

### Decisions taken

- **No default model.** A result has to name what produced it, and a default would let a sweep
  run without anyone choosing or recording which model answered. `KDA_LLM_MODEL` is required.
- **The key is a `SecretStr`**, travels in a header, and is asserted absent from `repr`. A key
  that reaches a log or an artifact has to be rotated.
- **An unreadable answer produces nothing.** Fences and surrounding prose are tolerated; a
  relation outside the schema or a confidence outside [0, 1] is not. The pair stays unanswered,
  coverage reports it, a later run retries it. Nothing is guessed.
- **Rate limits and 5xx are retried with backoff and jitter; 401 is not** — it will not fix
  itself and retrying wastes the allowance.
- **Answers are appended and flushed one at a time**, and a re-run asks only what is missing.
  650 pairs against a free tier will not complete in one go.
- Free-tier models are rate-limited, often quantised and withdrawn without notice. ADR-0009's
  revision records this as a limitation the thesis should state rather than have a panel find:
  the claim should name the specific model and note it was free-tier.

### Found on first contact with the real gateway

The sweep crashed on its first pair: `response.json()` raised, because **OmniRoute streams by
default** and the body is a Server-Sent Events feed rather than one JSON object. The request
now sets `stream: false`, and a body that still cannot be parsed is treated as an unreadable
answer instead of an exception — which had been the stated intent for a malformed *answer* but
was never implemented for a malformed *body*, so one bad response would have killed a sweep of
hundreds. Timeout default raised to 120s; the free providers are slow.

Also learned: WSL cannot reach the gateway on `127.0.0.1`. It listens on `0.0.0.0:20128` on
the Windows host, so WSL needs the host address from `ip route show default`, which changes
between WSL restarts.

## Phase 8 (part two) — persistence and the lecturer's review screen, 2026-08-02

Branch `feature/curriculum-review`, off `feature/cbc-dag-bootstrap` so the concept list comes
with it. Four tables and a migration, a repository behind a Protocol, an import CLI, four HTTP
routes, and the review screen. 260 backend tests, 54 frontend.

### Decisions taken

- **The curriculum tables are self-contained**, not pointed at `knowledge_component`. Those
  rows are Junyi exercises with attempt data behind them; a concept read out of a syllabus has
  none and may never acquire any. A foreign key would assert a correspondence nobody has
  established and would make the review depend on ingestion having run.
- **Removed edges are stored beside kept ones under a `kept` flag**, not discarded, so the
  screen can show what refinement cut and why.
- **Verdicts are keyed by sub-domain, reviewer and edge.** Two lecturers on one relation leave
  two rows, which is what inter-rater agreement needs; one lecturer changing their mind leaves
  one. Re-importing replaces the candidate and keeps the verdicts, because a verdict is about
  a relation rather than about the import that carried it.
- **`PUT` rather than `POST` for a verdict**: it is a value at a known key, and sending it
  twice should leave one verdict.
- **The repository is a per-request generator dependency**, unlike the cached graph and
  parameters — reviews are written as the lecturer works, so it is not read-mostly.
- **One relation at a time in the UI**, with the model's confidence and raw response on the
  card. A dense grid invites clicking down a column.
- **A hash router written in `app/`, not a routing library.** Two static routes need a lookup
  and a `hashchange` listener; the route lives in the URL so a link lands on the review screen
  and a reload does not return the lecturer to the dashboard.

### Found by the boundary checker, again

`import-linter` rejected the slice's own router test for importing `kda.api.errors`. It was
right: mapping a domain error to a status code is the composition root's job. The slice test
now asserts the route raises `UnknownSubDomainError`, and `api/tests` asserts that becomes a
404 — which is where that assertion belonged. The new slice has its own contract, eight in all.

### The bug the skipped tests were hiding

Docker was down for most of this branch, so 26 database-backed tests skipped. Prince started
it, ran the import, and it failed on a foreign key: `curriculum_concept` inserted before
`curriculum_sub_domain` existed.

Cause: **SQLAlchemy's unit of work orders inserts by `relationship()`, and a bare foreign key
does not create that ordering.** These tables have no relationships by design — they are
written once by an import and read by identifier, so relationships would add lazy loading and
cascade behaviour nothing needs — and with parent and children in a single flush, the child
went first. `Base.metadata.sorted_tables` is correctly ordered, which is what made this look
fine on inspection; that ordering governs schema creation, not the flush plan.

Fixed by flushing each level before the one that references it, with the reasoning stated at
the call site.

`test_a_candidate_round_trips` would have caught this on the first run. It was written, it was
correct, and it skipped. The lesson is not to write more tests but to **stop treating a skipped
database test as a pass** — the suite reported "260 passed, 26 skipped" and I reported the
skips honestly, but still handed over a migration path nobody had executed.

Now verified with the database up: **286 passed, 0 skipped**, migration applied, import stores
6 edges and 2 removals, the API serves them, a verdict records and the agreement updates.

### A second error, in the instructions rather than the code

The README told the reader to import the real S1–S2 concept list together with the synthetic
*fractions* proposals. Those describe different sub-domains, so nothing matched: 26 concepts
and zero relations imported, and the review screen correctly showed nothing to review. Both
demo commands now use the matching synthetic pair, and the README says why the mismatch
produces an empty review rather than an error.

The frontend instructions said `npm run dev`, which cannot work in this checkout: WSL inherits
a Windows npm shim that shadows the nvm-managed Node. Both README blocks now say `./npm.sh`
and explain the reason.

## Phase 8 (part one) — curriculum bootstrapping pipeline, 2026-08-02

Branch `feature/cbc-dag-bootstrap`. The `curriculum_authoring` slice: concept lists, pairwise
proposals with provenance, refinement, the review workflow, both agreement statistics, and a
CLI that runs the lot. 32 tests. **No result exists and none is implied.**

### Decisions taken

- **The LLM adapter is deferred, by Prince's decision on 2026-08-02.** Everything else is built
  first and a model plugs in at the `EdgeProposer` protocol when the rest is ready.
- **Results are built from a recorded file, not from live calls** — and would be even with the
  adapter present. Model answers are not reproducible and models are withdrawn, so a candidate
  DAG rebuildable only by asking again fails charter section 3. The adapter writes into the
  record; everything downstream reads it.
- **Both directions of every pair are asked**, and pairs the model declines are kept. Dropping
  them would shrink the denominator and flatter the acceptance rate.
- **Equal-confidence contradictions lose both directions.** Inventing a winner would put an
  edge in front of a lecturer that no answer supports.
- **Cycles break at the weakest edge**, deterministically, every removal logged with its reason.
- **Reviewers may reverse as well as accept or reject**, and `direction_error_rate` is reported
  apart from acceptance: a model that finds the right pair and flips it fails differently from
  one that invents a pair.
- **Model-expert and inter-rater agreement are never conflated.** Cohen's kappa for the second,
  raw agreement always beside it, and unanimity on one label reported as kappa 0.0 rather than
  1.0.
- ADR-0009 records all of the above.

### Verified end to end

Against the synthetic example, the pipeline resolves one contradiction, breaks one cycle at its
weakest edge, and reports `dr_uwase` accepting 0.667 and `mr_habimana` 0.833, with inter-rater
raw agreement 0.833 and kappa 0.600 — kappa below raw, which is the correction doing its job.
Those numbers describe `docs/examples/`, which is hand-written and marked synthetic in its own
contents. **They are not a result and must never be quoted as one.**

### The concept list exists, 2026-08-02

`docs/curriculum/linear-equations-s1-s2.txt` — **26 concepts, 650 ordered pairs**, from the
REB *Mathematics Syllabus for Ordinary Level S1–S3*, Kigali 2015: Topic Area ALGEBRA, S.1
Unit 3 and S.2 Unit 3. The PDF is in `backend/data/raw/`, gitignored and not committed;
its sha256 is recorded in the concept list's own source line, as is the credit the document's
copyright page requires.

Sub-domain chosen because it spans two school years and has real prerequisite structure,
rather than being a flat list of parallel topics.

Extracting the document whole interleaves its three columns, so each page was extracted and
read separately. A first pass done that way was **materially incomplete** and was rewritten:
the syllabus names four distinct methods for solving simultaneous equations — substitution,
comparison, elimination, Cramer's rule — where the first pass had one. They are kept separate
because they do not share prerequisites (Cramer's rule needs determinants, elimination does
not), and collapsing them would erase exactly the structure the study looks for.

Every displayed equation in the PDF is an image object and extracts as nothing. `y = mx + c`
and `mx + c = 0` were recovered from the surrounding prose and are recorded as such. One thing
was not recoverable: S.2 Unit 3 lists "Inequalities of the types:" followed by six formulae,
all images. No concept was invented for them, and the file says so.

Prince directed this be done without waiting for a lecturer. A lecturer confirming the list is
still worth doing and is no longer a blocker; the lecturer review the phase actually needs is
of the *edges*, which is a separate step.

### Blocked on Prince, not on code

- **A lecturer's time** to review the candidate edges. Two lecturers if inter-rater agreement
  is to be reported at all.
- **LLM credentials**, when the adapter is wanted. 650 pairs for this sub-domain.
- **Consent** for the lecturer review, ahead of collecting it — Law No. 058/2021, Phase 10.

### Not covered

- No persistence, no HTTP surface, no review screen. The screen is what a lecturer actually
  uses, and it needs the candidate and its verdicts stored rather than passed as files. Next
  branch.
- No live model adapter, by decision.
- `docs/examples/` is synthetic. It exists so the pipeline is demonstrable and testable before
  real inputs arrive, and is marked as such in the files themselves as well as in its README.

## Phase 7 (part one) — teacher dashboard, 2026-08-02

Branch `feature/dag-dashboard`. Vite + React 18 + TypeScript strict, in the charter's
layer structure, with 41 frontend tests. The student practice flow is the other half of the
phase and is not built.

### The bug it found

The HTTP trace built one shared tracer from population priors, so **the API ignored the Concept
Bank entirely**. A returning learner was told they knew nothing while the same dashboard showed
their banked mastery beside it. Tracers are now built per learner, with priors seeded from the
bank, which is what `kda.cli.session` already did — the two paths had silently diverged.

Verified against real data: learner `131169`, who has three banked components, now visits **1**
component and halts `all_mastered`. An unknown learner still gets the full **23**-component
cold-start walk. Before the fix both returned the 23-component trace.

### Decisions taken

- **`GET /api/v1/students/{id}/mastery` returns only what was probed.** Components with no
  learner-specific evidence are omitted, not returned at their population prior. A client
  receiving a number for every component could not tell the two apart, and the dashboard would
  end up painting population averages as though they were this learner's knowledge.
- **Three node states, not two.** Not-assessed is visually distinct from assessed-and-failed,
  and the states differ in fill, border and stroke pattern rather than hue alone, so they
  survive greyscale printing and colour vision deficiency.
- **Only the ancestor closure of the failed component is drawn** — the region the walk could
  have reached. Tens of nodes rather than 835, and drawing more would misrepresent what the
  tracer considered.
- **The DAG layout is written, not imported.** Longest-path layering plus a barycentre
  ordering pass, deterministic on ties, 15 tests. A layout that shifted between renders would
  make two screenshots of one diagnosis look like two diagnoses.
- **API responses are narrowed, not cast.** A renamed field fails at the boundary naming
  itself, rather than travelling as `undefined` until a blank posterior appears on screen.
- **Layer direction enforced by eslint** per layer, mirroring `lint-imports` on the backend.
- **Node 22 LTS via nvm**, pinned in `frontend/.nvmrc` and in the CI job. Decided with Prince;
  WSL had only a broken Windows npm shim on its PATH.
- Vite proxies `/api` to the backend, so there is no CORS configuration in any environment.

### Not covered

- The student practice flow. No probe-serving HTTP endpoint exists yet either: probing happens
  inside a trace, server-side, so an interactive session needs an API that does not exist.
- `entities/` holds only `mastery-state`. `knowledge-component` and `student` would be empty
  wrappers over a string today.
- No browser-level end-to-end test. The dev server, the proxy, all three endpoints and a real
  trace were exercised by hand and by `curl`; component behaviour is covered by vitest; nothing
  drives an actual browser.
- `frontend/npm.sh` exists because WSL inherits a Windows npm shim that shadows nvm's. It is a
  workaround for this machine, not part of the design.

## Phase 9, study 2 — gap localisation measured, 2026-08-02

The simulator landed first, on its own, as `b3d9f58` (PR #19): `SimulatedLearner`, `GraphView`,
`simulate_learner` and `choose_injected_gaps` in the diagnostics slice, with nine tests. That
commit deliberately carried no number. The study runner is the branch above.

**Headline: 0.135 exact localisation** over 200 simulated learners at a session budget of 160,
where no session is cut short, five probes per component, seed 20260801, threshold 0.95.
Wilson 95% interval [0.094, 0.189]. Artifact
`evaluation/results/gap_localisation_20260802T084337Z.json`.

The full curve, and the reasoning behind reporting one, is in the README under *Study 2*.

### The result is poor and the reason is now known

At the saturated budget, of 200 trials: 27 exact, 140 halting later than the injected gap, 8
earlier, 14 off path, 11 naming no gap at all. Starving the budget produces the opposite
error — at budget 5, off-path errors are 130 of 200, because unprobed components sit at priors
below the threshold and the walk runs to a root.

Spending enough probes removes the overshoot almost entirely (45 earlier-than-gap at budget 5
down to 8 at 160) without converting those trials into hits. They become halts that are too
late, because the injected gap itself read as mastered.

The artifact records the mean fitted parameters at the injected gap grouped by outcome, which
is what makes this explainable rather than merely observed. At budget 160:

| Outcome | n | P(L0) | Learns | Guesses | Slips |
|---|---|---|---|---|---|
| Exact | 27 | 0.493 | 0.107 | 0.379 | 0.124 |
| Later than gap | 140 | 0.684 | 0.151 | 0.443 | 0.093 |
| No gap named | 11 | 0.621 | 0.134 | 0.476 | 0.096 |

A component fitted with a guess rate near 0.44 is one an unmastered learner answers correctly
almost as often as a master does. No probe budget establishes non-mastery there. **The ceiling
is the discriminative power of the fits, not the traversal.**

Confirmed by running again at fifteen probes per component instead of five: accuracy falls to
0.080 at budget 320, and the trials halting late are *the same 140*. More probing at a
low-discrimination component drives the posterior up, because the BKT learning transition
raises it every opportunity while weak evidence barely lowers it. Kept as
`gap_localisation_20260802T084345Z.json`.

### Decisions taken

- Study logic lives in `features/diagnostics/gap_localisation.py` and is unit-tested; the
  script in `evaluation/` is a thin runner that loads real data and writes the artifact. This
  follows `predictive_accuracy.py` over `features/mastery/evaluation.py`.
- Wilson intervals rather than the normal approximation. With rates near zero the normal
  approximation returns bounds outside [0, 1], which cannot go in a thesis. Property-tested.
- Failed components are sampled only from those with at least three estimable prerequisites.
  Fewer gives the walk nothing to get wrong and would inflate the figure. Recorded in every
  artifact.
- Simulated learners get as many opportunities per component as the session may ask for, so
  the study measures the diagnostic's allowance rather than the simulator's supply.
- Both evaluation scripts now mark the recorded commit `-dirty` when the working tree is
  modified. A bare SHA on a result produced from uncommitted code looks reproducible and is
  not. Both current artifacts carry the suffix; re-running after the merge reproduces the same
  values against a clean SHA, since two runs of a configuration were byte-identical.
- ADR-0008 records all of the above.

### Debt cleared in the same pass, 2026-08-02

Prince asked for everything outstanding to be closed in one pass rather than handed back
piecemeal. What that turned up matters more than what it tidied.

**A bug the demonstration found that the tests could not.** Re-running the returning-learner
session end to end — the item that had been outstanding since Phase 5 — showed the Concept
Bank's upsert *replacing* `probes_served` rather than accumulating it. That field is the offset
`ReplayProbeSource` starts from, so a third session re-serves the attempts the second already
consumed. The double-counting fix worked for the first return and was silently broken for
every one after it. Seven unit tests covered the mechanism and none covered the accumulation,
because the existing test asserted the replacing behaviour as though it were correct.

Failing test first, then the fix: the verdict fields are replaced, `probes_served` accumulates.
Verified against real data — three sessions on learner 131169 at `division_2` now leave 9, 8,
then 7 unseen opportunities. Before the fix it held at 9, 9, 9.

**`kda.cli` — a second composition root.** The session demonstration spans four slices, which
ADR-0001 forbids a slice-internal module from doing, and `import-linter` refused it. A slice's
own CLI stays in the slice (`knowledge_graph.cli`, `mastery.fit_cli`); commands that cross
slices are assembled in `kda/cli/` exactly as `kda/api/` assembles the HTTP surface.
`kda.cli.session` runs one diagnostic session, banks it, and prints unseen-opportunity counts
so the effect is visible rather than inferred. It doubles as the Phase 10 demo command.

**Discriminability, reported not acted on.** Prince chose this over changing the halt
condition. `TraceStep` carries `(1 - slip) - guess` and a `weak` flag below 0.6; the trace
explanation and the API both surface it; the walk is unchanged, which is pinned by a test.
ADR-0008 decision 5.

**The threshold sweep ADR-0007 asked for**, now delivered. It vindicates 0.95 on evidence —
better than every lower threshold, and matched by 0.99 only at 54% more probes. Worth saying
in that order: 0.95 was fixed from the literature before the study existed.

**`fit_cli` checkpointing**, `.python-version` at 3.11.15, CI `uv` aligned to 0.11.33, and a
`knowledge_graph` router serving the DAG that Phase 7's dashboard needs.

### Refactors made along the way, each because the alternative was worse

- `SqlAlchemyKnowledgeGraphRepository.load_graph()` added, and `api/dependencies.get_graph`
  rewritten to use it. Loading the persisted graph was previously done by reaching into
  `knowledge_graph.models` from the API with two `type: ignore` comments; the study would have
  been a second copy of the same boundary crossing.
- `KnowledgeGraphWriter` split out of `KnowledgeGraphRepository`. Ingestion only writes, so
  requiring the full protocol forced a test double to implement a read it never performs.
- `ReplayProbeSource` now takes a `Mapping` rather than a `dict`, since it only reads. This
  removed a `type: ignore[arg-type]` in `test_session.py`.
- Root `ruff.toml` extending the backend configuration, pre-commit widened to
  `^(backend|evaluation)/`, and two CI steps added. `evaluation/` had never been linted or
  format-checked: the hooks and CI both ran only inside `backend/`, so `ruff check .` meant
  two different things in two directories.
- Routers are now built by the composition root and handed their provider, rather than
  importing `kda.api.dependencies`. Both of them did, which inverted the layering ADR-0001
  sets out. Found by `import-linter` within minutes of adding it — including in the
  knowledge_graph router written the same hour, which had copied the existing pattern.
- `AttemptLog.responses_for(student)` added, since nothing could retrieve one learner's
  history in the shape `ReplayProbeSource` asks for.
- `ComponentNotInGraphError` added and mapped to 404. A lookup miss was previously going to
  have to reuse `UnknownPrerequisiteError`, which means something else: an ingestion fault.

### Not covered

- Simulated learners only, one injected gap each, and the learner model and scoring model
  share parameters. Stated in the README and ADR-0008 as a bound on the claim.
- The 11 trials naming no gap are cases where the diagnostic reports the learner has mastered
  the component they are recorded as having failed. Reported, not fixed: every one has a
  fitted P(L0) high enough to clear the threshold on weak evidence, so it is the same finding
  as the headline rather than a separate defect.
- Both artifacts record their commit with a `-dirty` suffix, having been produced before the
  branch was committed. Re-running after the merge reproduces the same values against a clean
  SHA; two runs of a configuration were identical, so this is a provenance formality rather
  than an open question.

## RESOLVED 2026-08-02: fit_cli persists once at the end, so an interrupted run loses everything

Fixed. Each fit is appended to `data/raw/fit_checkpoint.jsonl` as it completes and a re-run
resumes from it; the file opens with the configuration it was produced under and a run whose
settings differ refuses to resume rather than mixing fits. The checkpoint is deleted once the
database holds the run, so a stale one cannot be silently reused. The original account follows.

An earlier attempt at the full fit reached **341 of 527** components over roughly an hour and
was then killed with the process, not by the program. Because `fit_cli` accumulates every
parameter set in memory and calls `replace_all` once at the very end, all 341 fits were lost.

**The full fit has since succeeded** — 835 components stored (527 fitted, 308 pooled) in 45.9
minutes, and again in 17.9 minutes on a warm cache with identical pooled parameters. The
completeness check passed: `sum(opportunities)` across the stored components equals
25,925,992, exactly the row count in the reduction report. So this is a fragility, not an
outstanding failure.

It is still worth fixing, because a run of that length will be interrupted again:

1. **Persist incrementally.** Fit in batches and upsert each, so an interrupted run keeps its
   progress. `replace_all` becomes an upsert, or the CLI grows a `--resume` that skips
   components already stored.
2. **Check memory across the loop.** The killed run coincided with WSL consuming roughly
   10 GB. Whether that was a leak across pyBKT fits or ordinary swap growth was never
   established, and it should be measured before assuming the successful runs were not luck.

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

Reconciled against the code on 2026-08-02. Entries that had been fixed or overtaken are struck
from the list rather than left to mislead; what closed them is recorded under the 2026-08-02
section above.

- `pyBKT` 1.4.2 cannot be installed by `uv`: its sdist metadata declares version 1.4.1 while the filename claims 1.4.2, and it publishes no wheels at all. Pinned to 1.4.1. Still true; external and not fixable here.
- The checkout lives in the WSL virtual disk, which is less visible than a Windows folder and would be lost if the distribution were reset. `origin` is the backup, so push at the end of every working session rather than at the end of a phase.
- **The Windows clone at `Documents/clones/knowledge-dependency-analyzer` is stale**, sitting at `396a879` (PR #2) — nineteen pull requests behind. It is not a second working copy; reading the README or any source there shows the Phase 0 skeleton. Either refresh it or delete it, because it is a trap for anyone opening the project from Windows.
- The `docker` CLI is not available inside WSL at all: Docker Desktop's WSL integration is off for this distribution, so `docker compose ps` reports "command not found". Postgres is nonetheless reachable on `localhost:5433` because Docker Desktop publishes the port on the Windows host, which WSL can reach — every `requires_database` test runs rather than skipping. Container lifecycle has to be driven from Windows until integration is enabled. This supersedes the earlier `docker-credential-desktop.exe` PATH note, which was about a problem one layer further on.
- The workflow's triggers are `push` to `main` and `pull_request`, so pushing a feature branch fires neither. CI first runs when the pull request is opened. Accepted rather than debt: adding a branch-push trigger would run every PR's checks twice.
- The mastery threshold is a single global constant rather than per-component, and the same is now true of the weak-discriminability bound. Both are single-sourced in `Settings` and both are swept by study 2, so the effect of each is measured rather than assumed.
- `entries_from_session` banks one row per probed component per session. A learner probed at many components across many sessions accumulates rows linearly; no pruning or retention policy exists. Fine at the sizes involved here, and a Law No. 058/2021 retention question for Phase 10 rather than a performance one.

Added 2026-08-06:

- ~~**Both gap-localisation artifacts were produced from a modified working tree.**~~ Closed 2026-08-12. Configuration A was re-run at `bdb2942` and B at `be2aea7`; each reproduced its original to every recorded decimal, so study 2's numbers are demonstrated rather than believed. The two original `-dirty` artifacts remain on disk and still show as unreproducible on the evaluation screen, which is correct — they were, and keeping them is what makes the reproduction visible.
- **Postgres was not reachable during the 2026-08-06 verification run**, so 26 `requires_database` tests skipped rather than ran. Docker Desktop was simply not running on the Windows host; ports 5433 and 20128 were both refused. This does not contradict the standing note below — when Docker Desktop is up, the port is published and the tests run. It does mean the DB-backed tests on `feature/llm-proposer` were last exercised on 2026-08-03, and CI is what covers them now.

Closed on 2026-08-02:

- ~~CI pins `uv` 0.11.32; the host has 0.11.33.~~ Aligned to 0.11.33.
- ~~The `knowledge_graph` slice has no `router.py`.~~ Added, with `GET /api/v1/graph` and `GET /api/v1/graph/components/{id}`, which is what Phase 7's dashboard reads.
- ~~`structlog` runs on its defaults — no logging configuration module exists yet.~~ Overtaken by Phase 6: `platform/logging.py` configures it, JSON when not attached to a terminal.
- ~~The interpreter is pinned to the 3.11 series, not to an exact patch.~~ `backend/.python-version` pins 3.11.15.
- ~~Slice import boundaries from ADR-0001 are conventions checked by review.~~ Enforced by `import-linter`, in CI and pre-commit. They had in fact slipped: the API was reaching into `knowledge_graph`'s ORM models, and both routers imported the composition root.
- ~~`fit_cli` persists once at the end, so an interrupted run loses everything.~~ Each fit is checkpointed as it completes and a re-run resumes, refusing to resume across a configuration change.

## Next 3 actions

Updated 2026-08-12. The first two are not code, and that is the point: everything the agent can
build alone is now built, and both remaining gates need people whose time has lead time.

1. **A lecturer at `#/review`.** Phase 8's gate. 170 candidate relations are stored and the only
   verdicts on them are the 18 test rows described under *Phase*, so there is no agreement
   statistic and the novelty claim currently has a pipeline behind it and no evidence. Clear the
   test verdicts first. One afternoon closes it; two lecturers are needed if inter-rater kappa is
   wanted, and the charter's Phase 8 gate asks for it. **Only Prince can arrange this, and it is
   the longest pole on the board.**
2. **Participants for Phase 9, study 3.** System Usability Scale, 5–8 consented people, on the
   practice and review screens. Same lead-time problem; start recruiting now rather than when
   there is a slot for the sessions.
3. **Phase 10's thesis artifacts.** With study 2 now reproducible from clean SHAs, the two
   remaining actions above are both blocked on other people, so this is the next thing the
   agent can advance alone: architecture and sequence diagrams, results tables and figures, the
   ADR set, and the Law No. 058/2021 data-protection section.

Then, in order of value: Phase 10's thesis artifacts, and Phase 7's student practice flow. The
practice flow needs an HTTP endpoint for serving probes interactively, which does not exist —
probing currently happens inside a trace, server-side. It is first on the charter's order of
sacrifice and the dashboard is the demo, so it is genuinely optional.

Deferred deliberately: the Concept Bank's signed JSON export/import mock, which the charter
scopes as a mock and places first in the order of sacrifice.

Standing constraint: feature freeze is 27 August, 9 days out. Phase 9 must not be sacrificed.
On the charter's order of sacrifice — frontend polish first, then Phase 8's breadth, then the
export/import mock — Phase 8 staying at one sub-domain is the plan, not the fallback.
