# ADR-0006: Reduce the problem log off-machine, fit the model on it

- Status: accepted
- Date: 2026-07-29

## Context

Phase 2 needs `junyi_ProblemLog_original.csv`: 25,925,992 rows, 2,668,566,436 bytes, and
seventeen columns. Two facts about the development machine decide what can be done with it.

The Windows volume has 3.8 GB free of 237.7 GB. The WSL filesystem reports 953 GB available,
but that is a sparse virtual disk whose backing file lives on `C:`, so it can only grow into
those 3.8 GB. Storing the CSV locally would consume two thirds of the remaining space on the
system volume, with Docker images, the WSL disk and the `uv` cache all growing into the same
place.

The machine is also an Intel i5-7300U — two physical cores at 2.6 GHz — with 7.7 GB of RAM
visible to WSL. Loading a 2.5 GB CSV into pandas expands several-fold in memory, so the file
cannot simply be read whole either.

The file is held in Google Drive, where it was extracted from the archive.

## Decision

The problem log stays in Drive. It is reduced **once**, off-machine, to the five columns BKT
reads, and written as Parquet. Everything after that — fitting, cross-validation, and every
number that reaches the thesis — runs locally on the pinned environment.

```
Drive: junyi_ProblemLog_original.csv (2.49 GB, 17 columns)
  -> Colab clones this repository and runs
     python -m kda.features.mastery.reduce_cli <source> <destination>
  -> Parquet + a JSON report naming both checksums and the commit
  -> downloaded once, held locally, used by every later phase
```

Three properties make this defensible rather than merely convenient.

**The reduction code lives in the repository, not in a notebook.** Colab clones the repo and
invokes a module. Nothing is typed into a cell. There is therefore no second copy of the
logic to drift from the one under test, and the reduction is covered by the same suite and
the same CI as everything else.

**`pyBKT` never runs off-machine.** The reduction imports only pandas and pyarrow. Colab
chooses its own Python version, and ADR-0003 records that `pyBKT` publishes compiled wheels
for cp36 to cp311 only — on 3.12 it silently returns NaN. Keeping the estimator local, where
the interpreter is pinned to 3.11 and `verify_mastery_backend()` runs at startup, means the
one environment we cannot control never touches the one component that fails quietly.

**The reduction is a projection.** It drops columns and never rows. Any filtering — the
data floor of roughly fifty students and fifteen opportunities, for instance — happens later,
in code that is version-controlled and documented, so it stays visible and arguable. A
filter applied here would be invisible in the artifact and impossible to audit afterwards.

The CLI writes a JSON report beside the Parquet holding the SHA-256 of both files, the row
and cardinality counts, the interpretation chosen for `time_done`, and the commit that
produced it. That artifact is what makes a later result traceable to an exact input.

## Alternatives considered

**Read the CSV from Drive on every run.** Rejected. It is slow, it depends on a personal
Drive account and network conditions, and Phase 9 re-reads its input many times under
five-fold cross-validation. It also fails charter section 3: a clean checkout could not
reproduce a number without credentials that are not part of the repository.

**Run BKT fitting in Colab too.** Rejected for now, and the reason is specific rather than
general. Colab is faster than this laptop and it would be the obvious place for heavy
cross-validation. But it controls its own interpreter, and the one dependency that matters
fails silently on the wrong one. Adopting it would mean pinning and verifying a Colab
environment, and publishing that as part of the reproduction instructions. If local fitting
proves too slow in Phase 9 the question reopens, with a measurement behind it — and
`verify_mastery_backend()` returning `COMPILED` would be the precondition.

**Keep the CSV locally and free space on `C:`.** Rejected as the primary plan. Freeing a few
gigabytes is worth doing regardless, but building the pipeline around a volume with 1.6% free
space invites a failure in the last week of the build.

**Subsample the log to something that fits.** Rejected. Sampling is a preprocessing decision
that changes every reported number, and taking it for storage reasons rather than
methodological ones would be exactly the kind of undocumented choice section 3 forbids.

## Consequences

- The local repository never holds the raw log, so a clean checkout plus the Parquet and its
  checksum is enough to reproduce every downstream result.
- There is a manual step: the Parquet has to be fetched from Drive once. It is recorded in
  the README's getting-started section, and the report artifact makes it verifiable.
- The reduction is reproducible but not currently re-run in CI, because CI has no copy of a
  2.5 GB input. Its logic is covered by tests against fixtures instead.
- If Drive becomes unavailable, the log can be re-obtained from PSLC DataShop; the report's
  source checksum identifies whether a replacement is the same file.
- Colab is a dependency of the *setup*, not of the *system*. Nothing in the running
  application knows it exists.
