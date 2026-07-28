# ADR-0001: Organise the backend by feature slice, not by technical layer

- Status: accepted
- Date: 2026-07-28

## Context

The backend has to hold six distinct capabilities: prerequisite graph construction, BKT
mastery estimation, backward tracing, diagnostic probes, the Concept Bank, and curriculum
authoring. The traditional layout for a FastAPI project groups code by technical role —
`routers/`, `services/`, `models/`, `schemas/`, `utils/`.

I am one person building this in a month, and I will be asked to explain any part of it
from memory in front of a panel. The layout has to make the system's purpose legible.

## Decision

Organise `backend/src/kda/features/` by capability. Each slice owns its router, service,
algorithm, repository, schemas, errors, and tests in one directory. Cross-cutting concerns
live in `platform/`, shared domain types in `domain/`, and `api/` is a thin composition
root that only wires feature routers together.

Boundary rules, enforced by review:

- A slice may import from `domain/`, `platform/`, and its own internals, and nothing else.
- Cross-slice access goes through the target slice's `__init__.py`, never into internals.
- No slice imports another slice's `repository` or `router`.
- A circular import between slices means the boundary is wrong; fix the boundary rather
  than defer the import.
- A type needed by two slices belongs in `domain/`.

## Alternatives considered

**Layer-first (`routers/`, `services/`, `models/`, `utils/`).** Rejected. It scatters one
behaviour across four directories, so understanding backward tracing would mean opening
four files in four places. It makes deletion dangerous, because nothing tells you which
parts of `services/` belonged to the capability you are removing. And it reliably grows a
`utils/` module that becomes a dumping ground with no owner and no boundary.

**A single module per capability, flat.** Rejected as too coarse: the tracer, its
persistence, and its HTTP contract have genuinely different reasons to change, and folding
them into one file makes the algorithm hard to find and hard to test in isolation.

## Consequences

- A capability can be read, tested, or deleted as a unit.
- Tests sit beside the code they exercise, so a slice's test surface is obvious.
- The import rules are a real constraint. Where two slices genuinely need to share
  something, the honest fix is to promote the type into `domain/`, which costs a small
  amount of ceremony each time.
- There is more nesting than a layered project of this size would have. I accept that in
  exchange for the boundaries.
- The rules above are currently conventions checked by review. If they start being
  violated, an import-linter configuration is the cheapest way to enforce them mechanically.
