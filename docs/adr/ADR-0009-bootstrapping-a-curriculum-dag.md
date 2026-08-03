# ADR-0009: Bootstrapping a curriculum DAG, and what counts as evidence for it

- Status: accepted
- Date: 2026-08-02

## Context

Phase 8 is the project's original contribution. The claim is that a language model can
bootstrap a prerequisite graph for a curriculum sub-domain which human experts then validate,
and that the validation data is the evidence for it. Everything about how that data is
produced and recorded therefore matters more here than anywhere else in the system: this is
the part a panel will treat as the novel work and press hardest on.

Two inputs are not the repository's to invent. The concept list belongs to a syllabus, and the
proposals belong to a model. Both are supplied from outside.

## Decision 1: the proposer is a protocol, and the record is what results are built from

`EdgeProposer` takes ordered pairs and returns proposals. Nothing downstream knows or cares
where they came from.

The live adapter is deferred by Prince's decision — the pipeline, the review workflow and the
statistics are built first, and a model plugs in at this seam when the rest is ready. That
ordering has a benefit beyond scheduling: every stage is testable, demonstrable and reviewable
today, without credentials, a network, or a bill.

More importantly, the record rather than the model is what a result is built from, and that
would be true even with the adapter in place. A model's answers are not reproducible: the same
prompt on the same model can differ between calls, and models are revised and withdrawn. A
candidate DAG that could only be rebuilt by asking again would not satisfy section 3 of the
charter, which requires a result to be reproducible from a clean checkout. So the adapter's job
is to write answers into a JSON Lines record as it receives them, carrying the model id, prompt
version, temperature, seed and the raw response for each; everything after that reads the
record. The thesis then reports what was actually said, not what the model would say today.

## Decision 2: every ordered pair is asked, and declined pairs are kept

Prerequisite is asymmetric, so (a, b) and (b, a) are different questions. Asking both is what
makes a contradiction detectable rather than assumed away.

Pairs the model says are unrelated are recorded rather than dropped. A pair that was asked and
declined is evidence about the model, and discarding it would make the acceptance rate look
better than it is by shrinking the denominator.

The cost is n(n-1) calls: 870 for a 30-concept sub-domain. That cost is the reason the charter
scopes this to one narrow sub-domain, and the reason `ProposalSet.coverage` exists — a partial
run must report what fraction of the sub-domain was actually asked, so no rate is mistaken for
a statement about the whole.

## Decision 3: contradictions and cycles are resolved by confidence, and every removal is logged

A model answering each pair independently has no obligation to be consistent. Three resolutions,
in order:

- **Both directions asserted, different confidence.** The weaker loses.
- **Both directions asserted, equal confidence.** Both go. The model has said each precedes the
  other with equal conviction, which establishes nothing; inventing a winner would put an edge
  in front of a lecturer that no answer supports, and they would have no way to tell.
- **A cycle.** The weakest edge on it is removed, repeatedly, until the graph is acyclic.
  Confidence is the only ranking the proposals carry, so it is the only non-arbitrary basis.
  Ties break on the concept names, so a re-run removes the same edge.

Every removal is recorded with its reason and its detail. That log is not diagnostics: the
lecturer is judging what the model proposed, and a stage that quietly tidied the proposals
before they saw them would be reviewing this pipeline rather than the model.

## Decision 4: a reviewer may reverse, not only accept or reject

An LLM that identifies a genuine relation and points it the wrong way is failing differently
from one that invents a relation. Collapsing the two into "rejected" would hide the distinction
the thesis is most likely to be questioned on, so `direction_error_rate` is reported separately
from the acceptance rate.

Unreviewed edges are reported as unreviewed rather than defaulted either way. Accepting them
silently would put the reviewer's name on a judgement they did not make.

## Decision 5: two statistics, never conflated

- **Model-expert agreement** — how often the expert accepted what the model proposed. With one
  lecturer this is the entire quantitative result, and it is what the claim rests on.
- **Inter-rater agreement** — how often two experts agreed with each other. It says nothing
  about the model. It is the check on whether the task is well enough defined for the first
  number to mean anything, and it requires two reviewers; with one, the tooling says so rather
  than producing something.

Cohen's kappa is used for the second, being exactly two raters, over only the edges both
judged. Raw agreement is reported beside it, because kappa is a correction to raw agreement and
reading either alone invites misreading. The failure to watch for is high raw agreement with
low kappa: it means the reviewer accepted nearly everything, so the review confirmed little.
When both raters use a single label throughout, expected agreement is 1, kappa is undefined,
and it is reported as 0.0 rather than as perfect agreement.

## Consequences

- The whole pipeline runs today with no model and no credentials, and is covered by 32 tests.
- No result exists yet. The examples in `docs/examples/` are synthetic and say so in their own
  contents, so a reader who meets one downstream still learns immediately that it is not
  evidence.
- The gate for this phase — a candidate DAG, at least one lecturer's review, an agreement
  statistic — is blocked on two things this repository cannot supply: the syllabus concept list
  and a lecturer's time. Both are Prince's to obtain.
- A reversal can reintroduce a cycle the candidate had none of. `apply_reviews` validates its
  result as a DAG like any other graph here, so that surfaces as `CyclicPrerequisiteError`
  rather than as a graph the tracer cannot walk.

## Revision, 2026-08-02: the adapter, and the gateway behind it

Decision 1 deferred the live adapter. It is now built, and one thing about it is worth
recording because it shapes what the thesis can claim.

Prince chose **OmniRoute**: a self-hosted, MIT-licensed gateway that fronts many providers
behind one OpenAI-compatible endpoint, runs locally on port 20128, and needs no credentials by
default. The adapter therefore speaks that API against a configurable base URL, so the provider
is a setting rather than a code path. The model id is deliberately **not** defaulted: a result
has to name what produced it, and a default would let a sweep happen without anyone choosing or
recording which model answered.

Two consequences of this gateway in particular are worth stating.

**An empty API key is legitimate.** The adapter's first version refused to start without one,
which was correct for a hosted service and would have blocked the configuration actually in
use. The header is now sent only when there is a key.

**The model that answers is recorded, not the one requested.** OmniRoute's `auto` aliases route
across providers per call, so a single sweep requesting `auto/cheap` can be answered by several
different models. Each proposal therefore records the model the gateway reports in its response,
falling back to the requested name only when the response does not say. Without this the thesis
could not name what produced its result, which is the one thing a claim of this shape must do.
It also means a sweep's proposals may legitimately carry different model names, and any write-up
should report the distribution rather than a single name.

Running locally has a second, smaller benefit: the concept names — curriculum content, not
personal data — leave the machine only to whichever upstream provider OmniRoute forwards to, and
nothing else about the project does.

Free-tier models bear on the claim and should be stated as a limitation rather than discovered
by a panel. They are rate-limited, frequently quantised, and withdrawn without notice. The
first two affect how long a sweep takes and possibly how good the proposals are; the third is
the one that matters for reproducibility, and it is exactly why decision 1's recorded file is
authoritative. A thesis sentence claiming "an LLM can bootstrap a prerequisite graph" should
name the specific model and note that it was a free-tier offering, because the result may not
generalise to a stronger one — or may understate what a stronger one could do.

An answer the parser cannot read produces no proposal at all. Models wrap JSON in fences and
add prose, and that is tolerated; a relation outside the schema or a confidence outside [0, 1]
is not. The pair simply stays unanswered, `coverage` reports it, and a later run retries it.
Inventing a reading would put a fabricated answer into the evidence, which is the one thing
this phase cannot afford.

## Not decided here

The persistence, HTTP surface and review screen are not built. The screen is the artefact a
lecturer actually uses, and it needs the candidate graph and its verdicts stored rather than
passed as files; that is the next branch.
