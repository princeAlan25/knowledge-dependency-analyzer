# ADR-0004: Keep the working copy inside the WSL filesystem

- Status: accepted
- Date: 2026-07-28

## Context

ADR-0003 puts the runtime on Linux, which on this machine means WSL2. That leaves a second
question it did not answer: where the working copy lives. Windows and WSL2 see each other's
files, so both arrangements work, and the obvious one is to leave the repository in
`C:\Users\PrinceAlan\Documents\clones\` and reach it from WSL through `/mnt/c`.

That mount is a 9p filesystem bridge, not a native one. Every file operation crosses a
protocol boundary, and Python tooling is unusually sensitive to this because it stats and
opens thousands of small files per run.

I also hit a related problem: with the checkout on `/mnt/c`, the virtualenv could not live
at the default `backend/.venv` without landing on the slow mount too, so it had to be moved
to `~/.venvs/kda` and selected through `UV_PROJECT_ENVIRONMENT`. That variable has to be
exported in every shell, and the pre-commit `mypy` hook does not set it.

## Decision

The working copy lives at `~/knowledge-dependency-analyzer` inside the WSL filesystem. The
virtualenv stays at its default `backend/.venv`. Editing is done from Windows through VS
Code's Remote-WSL extension, which runs the editor's language server inside Linux against
the same interpreter as the tests. Git is run from the WSL shell, so the pre-commit hooks
execute.

No `UV_PROJECT_ENVIRONMENT` is needed anywhere, which also means the local invocation now
matches CI exactly.

## Measurements

Same commit, same machine, same Python 3.11.15. Steady-state figures, taken after a warm-up
run, with the cold `mypy` timings measured against an empty `.mypy_cache`.

| | Source and venv on WSL fs | Source on `/mnt/c`, venv on WSL fs | Both on `/mnt/c` |
|---|---|---|---|
| `uv sync --frozen` | 6.9 s | ~15 s | 363 s |
| `mypy --strict` cold | 54 s | 134 s | 274 s |
| `mypy --strict` warm | 0.7–1.9 s | 16.9–46.5 s | 38 s |
| `pytest` | 3.9 s | 6.5–7.3 s | 105 s |

Two things stand out. The warm `mypy` figure is the one that matters day to day, because it
runs on every commit through the hook and constantly during development; twenty seconds is
enough to make me stop running it. And installing into a virtualenv on `/mnt/c` takes six
minutes, because `uv` cannot hardlink across the filesystem boundary and falls back to
copying every file.

The 3.9 s `pytest` figure also matches the 3.62 s that CI reports on `ubuntu-latest`, so the
local environment now behaves like the one that produces the authoritative results.

## Alternatives considered

**Leave the checkout on `/mnt/c` with the venv at `~/.venvs/kda`.** Workable, and it keeps
the project visible in Windows Explorer. Rejected on the numbers above, and because the
`UV_PROJECT_ENVIRONMENT` requirement is a standing trap: any shell or tool that forgets it
silently builds a second environment on the slow mount.

**Keep both copies, with the WSL one primary.** Rejected. Two working copies of one
repository is how the tree was clobbered earlier the same day this was decided. A stale
duplicate is worse than an inconvenient path.

**Develop natively on Windows.** Not available; see ADR-0003.

## Consequences

- The project is no longer under `C:\Users\PrinceAlan\Documents\`. It is reached through
  Remote-WSL, or at `\\wsl.localhost\Ubuntu\home\princealan\` when a Windows tool genuinely
  needs it.
- The checkout lives in the WSL virtual disk, which is less visible than an ordinary Windows
  folder and would be lost if the distribution were reset. Pushing to `origin` is therefore
  the backup, and it needs to happen at the end of every working session rather than at the
  end of a phase.
- Git runs from WSL, so `user.name`, `user.email` and a credential helper had to be
  configured there. The helper delegates to Git Credential Manager on the Windows side, so
  there is one set of GitHub credentials rather than two.
- The local quality gate and the CI gate now run identical commands in identical layouts,
  which removes a class of "works locally, fails in CI" difference.
