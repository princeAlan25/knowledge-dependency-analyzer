# ADR-0007: The halt condition and the mastery threshold

- Status: accepted
- Date: 2026-07-30

## Context

The backward tracer is the thesis. Everything before it prepares the graph and the mastery
estimates; everything after it presents or persists what the tracer decided. Two choices
determine what it reports, and both are the sort of thing a panel asks about directly: where
the walk stops, and what counts as mastered.

The graph makes this concrete. Its longest prerequisite chain is 65 edges, and
`solving_quadratics_by_factoring` has 139 ancestors. A learner failing that component has
139 candidate gaps behind them, so the halt condition is doing real work rather than
terminating a short walk.

## Decision 1: the gap is an unmastered component whose prerequisites are all mastered

Not the first unmastered ancestor, and not the deepest.

Halting at the *first* unmastered component found walking back is the naive reading of
"earliest", but it is wrong: the learner may not have mastered that component precisely
because something beneath it is missing, and reteaching it means teaching on top of a hole.

Halting at the *deepest* unmastered component is also wrong, in the other direction. Deep in
the graph sit components the learner may genuinely not have mastered but which are not
blocking anything they are ready to learn, and a diagnostic that sends a secondary-school
learner back to counting objects because a posterior dipped is not usable.

The useful stop is the earliest component the learner has **not** mastered but **is equipped
to learn**: unmastered, with every direct prerequisite mastered. That is the first place
teaching can succeed. A component with no prerequisites at all qualifies trivially, which is
correct — a root the learner has not mastered is exactly where to begin.

The walk is depth-first over prerequisites, in sorted order, returning the first such
component found. Sorting matters: without it two runs over identical data could name
different components when several branches qualify, and a diagnostic that is not reproducible
is not defensible.

A component reachable by several paths is assessed once. Re-assessment could not change the
verdict, and the graph has enough diamond structure that re-walking would be exponential.
This is safe because an unmastered assessment always terminates the walk — either by
returning a gap from deeper or by becoming the gap itself — so a memoised component that is
reached again is necessarily one that was found mastered.

## Decision 2: the mastery threshold is 0.95

Corbett and Anderson (1995) used P(L) ≥ 0.95 as the mastery criterion in the ACT Programming
Tutor, and it remains the standard reference point for BKT-based mastery decisions. Taking
the published value means the answer to "why 0.95?" is a citation rather than a preference.

It is deliberately strict. A lower threshold produces shorter, more tolerable diagnostic
sessions, and 0.85 is common in later work — but its provenance is thinner, and adopting it
would make the number look tuned. Given that this project's argument is interpretability, a
threshold that can be pointed at in the literature is worth more than one that shortens the
demo.

The value is single-sourced in `kda.platform.config.Settings.mastery_threshold` rather than
written into the tracer, because it is the parameter most likely to be varied. Phase 9's
gap-localisation study should report accuracy and mean probes-to-halt across a range of
thresholds, so the thesis can argue from a curve rather than from a constant.

## Decision 3: components with no fitted parameters use pooled parameters, and are probed

308 of 835 components cannot be fitted — 113 have no attempt data and 195 too little. That is
37% of the graph, so this is not an edge case the tracer can leave undefined.

Such a component takes parameters pooled from its topic, falling back to the graph-wide mean
where the topic is also thin, and the trace records the estimate as `pooled` rather than
`fitted`. Phase 4 then serves a diagnostic probe at that component instead of trusting the
inference.

This is the answer that fits what the system is for. A component with no history is not
unknowable; it is a component that must be **asked about rather than inferred**. The probe
mechanism already exists for exactly that reason, so an unfitted node becomes a node the
tracer questions directly — which is arguably a strength of the design rather than a hole in
it.

The alternatives were worse. Passing through such components without ever halting there means
that when the real gap is one of them, the trace reports something deeper — a wrong answer
rather than an honest one. Halting and reporting "unknown" is honest per node, but with 37%
of the graph unfitted a large share of traces would end without naming a gap, which fails
both the demo and the evaluation.

The cost is that a pooled estimate is a weaker claim than a fitted one, and the trace has to
say so. It does: every step carries its evidence source, and the rendered explanation shows
it.

## Consequences

- Every halt is explainable from the trace log alone: each visited component, its posterior,
  the evidence behind that posterior, and the verdict against a stated threshold.
- The walk is deterministic, terminates on any DAG, and never assesses a component twice.
- `TraceDepthExceededError` guards a runaway walk. On a graph validated acyclic it should be
  unreachable, so hitting it means the bound is too low for the data or the graph did not come
  through `PrerequisiteGraph` — both worth failing loudly for.
- Reporting a gap under a pooled estimate is a weaker claim than under a fitted one, and any
  evaluation of gap-localisation accuracy has to separate the two rather than pooling them.

## References

- Corbett, A. T., & Anderson, J. R. (1995). Knowledge tracing: Modeling the acquisition of
  procedural knowledge. *User Modeling and User-Adapted Interaction*, 4, 253–278.
