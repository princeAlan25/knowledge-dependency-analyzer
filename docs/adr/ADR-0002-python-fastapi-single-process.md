# ADR-0002: One Python process for both the API and the mastery engine

- Status: accepted
- Date: 2026-07-28

## Context

My strongest language is TypeScript, and my usual API stack is NestJS. The obvious plan
was therefore a Nest API with a small Python service alongside it for the knowledge tracing
work, since `pyBKT` is Python-only.

The mastery engine is not a peripheral component of this project. Backward tracing calls
into posterior mastery estimates at every visited node, so the API and the estimator talk
to each other constantly and on the critical path of the system's main behaviour.

## Decision

Build the whole backend as a single Python 3.12 service using FastAPI, with `pyBKT` called
in-process behind a `MasteryEstimator` protocol.

## Alternatives considered

**NestJS API with a Python ML sidecar.** Rejected. It buys familiarity in the layer I find
easiest and spends it in the layer that matters most. Concretely it would add: a
cross-process contract to design, version, and keep in sync; two dependency ecosystems and
two lockfiles; two deployment stories; serialisation of mastery state on every traversal
step; and a second failure mode (the sidecar being down or slow) in the middle of the
thesis's core algorithm. None of that appears in the thesis as a contribution.

**Rewriting BKT in TypeScript.** Rejected outright. `pyBKT` is the published, citable
reference implementation, and reproducing a documented baseline is a requirement of the
evaluation. A hand-rolled reimplementation would make every number I report contestable.

## Consequences

- I have to learn FastAPI, SQLAlchemy 2.0, and Alembic during the build. I judge that
  smaller than the integration cost above, and the FastAPI surface I need is narrow.
- The estimator is wrapped behind a protocol rather than called directly, so the `pyBKT`
  dependency stays replaceable and the tracer can be tested without fitting anything.
- The frontend remains React + TypeScript, so my TypeScript experience still applies where
  the demo is judged.
- Python packaging becomes a project risk rather than an afterthought. That risk has
  already materialised once; see ADR-0003.
