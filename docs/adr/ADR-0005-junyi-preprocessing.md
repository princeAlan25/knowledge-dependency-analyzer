# ADR-0005: Preprocessing decisions for the Junyi prerequisite graph

- Status: accepted
- Date: 2026-07-29 (open question resolved the same day, against the real table)

## Context

Knowledge tracing results vary enormously with preprocessing, and an unstated pipeline makes
a reported number meaningless. Section 3 of the charter therefore requires the preprocessing
to be written down in prose. This ADR records every decision taken when turning the Junyi
exercise table into the prerequisite DAG, so the graph any later result rests on can be
reconstructed exactly.

The source is the 2015 Chang, Hsu and Chen release, chosen over the 2020 Junyi Academy
Online Learning Activity dataset because it ships an explicit prerequisite structure rather
than requiring one to be derived. `junyi_Exercise_table.csv` has the columns `name`, `live`,
`prerequisites`, `h_position`, `v_position`, `creation_date`, `seconds_per_fast_problem`,
`pretty_display_name`, `short_display_name`, `topic` and `area`.

## Decisions

**1. Edges are directed from prerequisite to dependent.** An edge `a -> b` reads "a must be
mastered before b". A component's `networkx` ancestors are then exactly the knowledge it
presupposes, and backward tracing is an ancestor walk rather than a descendant walk. The
opposite convention would work equally well but would make every traversal read backwards
against the domain language, which matters in a system whose selling point is
explainability.

**2. The exercise name is the primary key.** No surrogate integer. The names are stable
within the release, unique, and human-readable, so a trace log naming
`counting_out_1_20_objects` is directly meaningful to a teacher, and joining against the
problem logs in Phase 2 needs no lookup table. The cost is a wider foreign key and a
dependency on the names not changing, which is acceptable for a fixed archival dataset.

**3. The prerequisite field is split on commas, and every fragment must resolve.** The
published column description is ambiguous: it is named `prerequisites` in the plural but
documented as "its prerequisite exercise (parent shown in its knowledge map)", singular.
Exercise names themselves contain underscores (`multiplication_0.5`), so underscore cannot
be the separator. Commas are used, because a comma cannot appear in an unquoted CSV field.

The important half of this decision is the failure mode. Any fragment that does not match a
row in the exercise table raises `UnknownPrerequisiteError` naming both components, rather
than being silently dropped. If the separator assumption is wrong, ingestion fails loudly on
the first affected row instead of producing a DAG that is quietly missing edges. A missing
edge would not raise anywhere downstream — it would just make the tracer stop short of the
real gap — so this is exactly the class of silent error the charter treats as
non-negotiable.

**4. Empty, `null`, `none` and `nan` mean "no prerequisite".** These markers appear in
exported CSVs from several tool chains. Treating them as literal exercise names would create
phantom root components.

**5. Ingestion replaces rather than merges.** The gate requires ingestion to be re-runnable
from clean, and a merge would leave edges from a previous run that the current table no
longer declares. Validation completes before anything is written, so a rejected table leaves
the previous graph intact rather than half-replacing it.

**6. Rows are not filtered by the `live` column.** Every exercise in the table becomes a
knowledge component regardless of whether it was live at export time, because a student's
historical attempts may reference an exercise later retired, and dropping it would break
those edges. This is revisited if the ingested statistics show a large retired population.

**6a. Identical repeated rows are collapsed; disagreeing ones raise.** The published table
contains 837 rows but 835 distinct names: `matrix_mul_two` and `matrix_app_fruit_oil` each
appear twice, identical in every field this pipeline reads and differing only in
`creation_date`. Collapsing them loses nothing. A repeat that disagreed on prerequisites,
topic or area would raise `DuplicateKnowledgeComponentError`, because the name is the
primary key and there would be no non-arbitrary way to pick a winner. The literal `N/A`,
which appears as the topic and area of retired exercises, is read as missing rather than as
a category called "N/A".

## 7. The published relation is cyclic; three edges are excluded by name

This resolves what was an open question when this ADR was first written. Measured against
`junyi_Exercise_table.csv`, SHA-256
`13292cc2c809985abbacedaba434e39aeb02a7fcb2a32f17b60c4d3f4d769546`: the table holds 837
rows, 835 distinct exercises and 981 declared prerequisite edges, and **it is not acyclic as
distributed.** It contains exactly three cycles:

| Cycle | Members |
|---|---|
| self-loop | `number_sense_length_l1` |
| self-loop | `proportions_1` |
| three-cycle | `simplifying_radicals` → `adding_and_subtracting_radicals` → `radical_multiplication_and_division` → back |

All 981 prerequisite names resolved to rows in the table, so decision 3 above is confirmed
by the data rather than merely assumed.

**The two self-loops are excluded** as data errors. An exercise cannot be its own
prerequisite under any reading; there is no interpretive choice to make.

**The three-cycle is broken by removing `simplifying_radicals -> adding_and_subtracting_radicals`.**
The basis is the dataset's own annotations rather than my judgement.
`relationship_annotation_training.csv` covers exactly one of the three edges and contradicts
it: for the pair (`adding_and_subtracting_radicals`, `simplifying_radicals`) it reports
`Prerequisite_avg = 7.56` on a 1–9 scale across nine annotators, where the score measures how
strongly Exercise_A must be completed before Exercise_B. The annotators therefore place
adding and subtracting radicals *before* simplifying them, which is the opposite of what the
exercise table declares. That makes this the one edge in the cycle the dataset itself
disputes, and the one to drop.

The exclusions are listed individually in
`features/knowledge_graph/preprocessing.py`, each carrying its reason, and each is logged
when ingestion runs. They are **not** produced by a cycle-breaking heuristic. A heuristic
removes whichever edge its traversal reaches first, so its output can change with iteration
order or a NetworkX upgrade, and the graph every downstream number rests on would stop being
reproducible. An enumerated list is auditable and stable; adding to it is a decision that
comes back to this document.

After the exclusions the graph is validated acyclic in the ordinary way, so this is not a
suppression of the check: a future revision of the dataset that introduced a new cycle would
still be rejected outright, and a listed exclusion that no longer matches anything is
reported as unmatched rather than ignored.

The resulting graph: 835 components, 978 edges, 98 roots, 292 leaves, 59 isolated, longest
chain 65 edges.

**Caveat, stated plainly.** The direction chosen for the radicals cycle rests on a single
annotated pair judged by nine people. It is the best evidence the dataset offers and it is
better than an unexplained choice, but it is one judgement rather than a settled consensus,
and a reviewer is entitled to disagree with it. Three edges out of 981 are affected, all
within one topic.

## Alternatives considered

**Derive the graph from `relationship_annotation_training.csv` instead.** That file carries
human judgements of prerequisite strength between exercise pairs, with mean and raw
annotator scores. Rejected as the primary source for this phase: it covers 1,131 pairs
against the full exercise table's structure, and using it would require choosing a
threshold on `Prerequisite_avg`, which is a modelling decision rather than an ingestion one.
It is a better fit for validating the DAG, and for the inter-rater agreement work in
Phase 8, so it is deliberately left unused here.

**Filter to a single topic or area to shrink the graph.** Rejected for now. The full graph
is small enough that NetworkX handles it in memory, and narrowing the domain would weaken
the evaluation. Revisit only if the ingested statistics show the graph is unexpectedly
large or disconnected.

## Consequences

- The graph is reproducible from the exercise table alone, and the ingestion report records
  the SHA-256 of the exact file used, so any later result can name the input that produced
  it.
- A malformed or cyclic table stops the pipeline instead of degrading it.
- The decisions above are testable, and each has a test: separator handling, missing-value
  markers, duplicate names, unresolvable prerequisites, cycle rejection, and replacement
  semantics.
- Decision 3 will need revisiting the moment the real table is parsed; that is the point at
  which the ambiguity resolves.
