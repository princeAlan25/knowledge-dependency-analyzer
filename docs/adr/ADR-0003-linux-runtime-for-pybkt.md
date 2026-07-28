# ADR-0003: Run the backend on Linux, and refuse to start on a pure-Python pyBKT build

- Status: accepted
- Date: 2026-07-28

## Context

I develop on Windows 11. During Phase 0 I fitted `pyBKT` on 200 simulated students with
known generating parameters (`prior=0.15, learns=0.20, slips=0.10, guesses=0.20`) to
confirm the toolchain worked. The fit returned `prior=NaN`, `learns=1.0`, and
`guesses=slips=0.5`, with one NaN prediction per student. No exception was raised.

The cause is in `pyBKT/fit/EM_fit.py`. The parallel dispatch of the expectation step is
wrapped in a guard:

```python
x = []
if __name__ == "__main__":
    with Pool(len(thread_counts)) as p:
        x = p.map(inner, thread_counts)
for i in x:
    ...
```

`EM_fit` is always imported, never run as a script, so `__name__` is never `"__main__"`.
The result list stays empty, every softcount stays zero, and the prior is computed as
`0 / 0`. The entire expectation step is unreachable code. The defect is present in both
1.4.1 and 1.4.2.

This only affects some installations. `pyBKT` publishes a compiled implementation of the
E-step (Eigen + OpenMP, built from its `source-cpp` tree), and a `py3-none-any` wheel
containing the pure-Python fallback above. Which one a given machine gets depends on both
the platform and the interpreter version. The published files for 1.4.1 are:

```
pyBKT-1.4.1-cp{36,37,38,39,310,311}-...-manylinux_2_17_{i686,x86_64}.whl
pybkt-1.4.1-py3-none-any.whl
pyBKT-1.4.1.tar.gz
```

Two consequences follow, and the second is the one that matters:

- On Windows there is no platform wheel at any version, so the resolver always falls back
  to the pure-Python one. Building from source on Windows is not a workaround either:
  `setup.py` passes `-fPIC -fopenmp -O2`, which MSVC rejects.
- **The compiled wheels stop at cp311.** There is no cp312 build, and 1.4.2 publishes an
  sdist and nothing else. On Python 3.12 the resolver therefore falls back to the
  pure-Python wheel *even on Linux*, or builds the sdist without the extension when no
  compiler is present. Moving to Linux is necessary but not sufficient; the interpreter
  version is an equally hard constraint.

The dangerous property is that it fails silently. A run produces numbers, they are the
wrong numbers, and nothing in the output says so.

## Decision

1. The backend runs on Linux. On this machine that means WSL2; in CI it is
   `ubuntu-latest`; a container is equivalent. Windows is the editor host only.
2. The backend targets **Python 3.11**, pinned by `requires-python = "==3.11.*"`. This is
   the newest interpreter for which a compiled `pyBKT` wheel exists. The pin is a
   correctness requirement, not a preference, and it must not be raised until upstream
   publishes a cp312 wheel or the pure-Python EM is fixed.
3. `kda.features.mastery.verify_mastery_backend()` detects which implementation is
   installed, by checking for the compiled `pyBKT.fit.E_step` module, and raises
   `BrokenMasteryBackendError` when only the pure-Python fallback is present. It runs at
   startup so the system refuses to serve rather than serve NaN.
4. A parameter-recovery test simulates learners from known parameters and asserts the
   estimator recovers them, that no fitted parameter sits at a bound, that predictions
   contain no missing values, and that AUC beats chance. It is marked
   `requires_working_pybkt` and skips where the compiled build is absent.
5. CI asserts the compiled backend is present before running the suite, so a skipped
   recovery test can never be mistaken for a passing one.
6. `scikit-learn` is pinned below 1.8. `pyBKT` probes sklearn metric functions with plain
   Python lists at import time, and 1.9.0 raises `AttributeError` on that, making `pyBKT`
   unimportable. 1.5.2, 1.6.1 and 1.7.2 were each verified to import cleanly.

## Alternatives considered

**Patch the pure-Python EM to dispatch serially.** It is a small change and would keep
Windows-native development. Rejected as the primary path for two reasons. First, the thesis
cites `pyBKT` as a published reference implementation; running a locally modified copy
invites the question of whether my patch changed my results, and answering it properly means
validating the patch against the compiled implementation anyway. Second, the pure-Python EM
is substantially slower, which matters for the five-fold cross-validation over many
knowledge components in Phase 9.

**Vendor a hand-written BKT EM.** Rejected. It is outside the declared scope, and it loses
the "reproducing a published baseline" argument the evaluation rests on.

**Develop inside a container on Windows without WSL2.** Not available: Docker Desktop's
Linux engine on this machine requires WSL2, which was not installed.

**Stay on Python 3.12 and build the extension from the sdist.** Rejected. It requires a C++
toolchain and Eigen on every machine that installs the project, including CI and whichever
machine runs the defence demo, and it replaces a published artifact with one compiled
locally from a 2023 `setup.py` against a current toolchain. The reproducibility argument the
evaluation rests on is stronger with the wheel the pyBKT authors published than with a build
of my own. Nothing in this project needs a 3.12-only language feature, so the pin costs
nothing.

## Verification

Run on WSL2 (Ubuntu 24.04.4) on 2026-07-28, with `requires-python = "==3.11.*"`:

- `uv sync` installs `pyBKT-1.4.1-cp311-cp311-manylinux_2_17_x86_64.whl`
  (`Root-Is-Purelib: false`), providing `E_step.cpython-311-x86_64-linux-gnu.so`.
- `verify_mastery_backend()` returns `MasteryBackend.COMPILED`.
- The parameter-recovery suite executes rather than skipping. Fitting 500 simulated learners
  over 30 opportunities from `prior=0.20, learns=0.15, slips=0.10, guesses=0.20` under seed
  20260801 recovers `prior=0.1884, learns=0.1599, slips=0.1005, guesses=0.2011` — every
  parameter within 0.012 of its generating value, with no NaN predictions.

The same commands on Python 3.12 resolve to the `py3-none-any` wheel and the guard raises,
which is what prompted this revision.

## Consequences

- Development, CI, and any deployment all run the same operating system and the same
  compiled wheel, which is a stronger reproducibility position than I had before.
- There is a one-time environment setup cost, and a dependency on WSL2 being present on any
  machine used for the defence demo.
- The guard and the recovery test are permanent. They cost a few seconds per run and they
  close off an entire class of silent numerical failure, which section 3 of the charter
  treats as non-negotiable.
- Windows contributors get a loud, actionable error instead of plausible wrong numbers.
- The project is held on an interpreter one version behind current, and will stay there
  until upstream ships a cp312 wheel. Raising `requires-python` without first re-running the
  parameter-recovery suite would silently reintroduce the defect.

## Revision history

- **2026-07-28, revised.** The original text asserted that `pyBKT` publishes compiled
  manylinux wheels and that running on Linux was therefore sufficient. That is wrong: the
  compiled wheels stop at cp311, and the project was pinned to 3.12, so a Linux install
  resolved to the broken pure-Python wheel. The error surfaced when `verify_mastery_backend()`
  raised on Linux — the guard this ADR introduced caught the mistake in its own reasoning.
  The decision to run on Linux is unchanged; the interpreter pin has been added to it, and
  the wheel-availability claim corrected against the PyPI file listing.
