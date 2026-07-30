# Reducing the Junyi problem log

`junyi_ProblemLog_original.csv` is 2.49 GB and cannot be held on the development machine;
see [ADR-0006](../adr/ADR-0006-problem-log-reduction.md). It is reduced once, in Colab,
to the five columns Bayesian Knowledge Tracing reads, and the Parquet result is what every
later phase uses.

Run this once per dataset revision. The output is deterministic, so re-running it on the
same source produces the same checksum.

## Before starting

The source file must be in Drive. Note its folder; the commands below assume
`MyDrive/Junyi/`.

**This repository is private, so Colab cannot clone it anonymously** — `git` prompts for a
username, Colab has no terminal to answer, and the clone fails with `could not read Username
for 'https://github.com'`. A token is needed.

Create a fine-grained personal access token at
`github.com/settings/personal-access-tokens`: this repository only, **Contents: read-only**,
with the shortest expiry that covers the work. Then in Colab open the key icon in the left
sidebar, add a secret named `GITHUB_TOKEN`, paste the token, and enable notebook access.

Storing it as a Colab secret rather than typing it into a cell keeps it out of the notebook
source and out of any saved output.

## In Colab

Open a new notebook. Nothing below is bespoke notebook code — Colab clones this repository
and runs a module from it, so there is no second copy of the logic to drift from the tested
one.

**1. Mount Drive.**

```python
from google.colab import drive
drive.mount('/content/drive')
```

**2. Clone the repository.**

Replace the branch with `main` once the work is merged.

```python
import os
from google.colab import userdata

os.environ["GH_TOKEN"] = userdata.get("GITHUB_TOKEN")
!git clone --depth 1 -b feature/bkt-engine \
    "https://x-access-token:$GH_TOKEN@github.com/princeAlan25/knowledge-dependency-analyzer.git"
```

**3. Install only what the reduction needs.**

`pyarrow` is the one thing Colab lacks. Colab's own pandas is left alone: pinning it to the
project's exact version conflicts with the `google-colab` package and risks breaking the
Drive integration, and the reduction is a projection whose output is checksummed, so a patch
difference in pandas would be visible in the report rather than silent.

`pyBKT` is deliberately **not** installed. It must not run here — Colab picks its own Python
version, and `pyBKT` publishes compiled wheels for cp36 to cp311 only, returning a silent
NaN prior on anything newer. See ADR-0003.

```python
!pip install -q "pyarrow==18.1.0"
```

**4. Check the module is importable before spending minutes on the file.**

```python
%env PYTHONPATH=/content/knowledge-dependency-analyzer/backend/src
!python -c "from kda.features.mastery.problem_log import KEPT_COLUMNS; print(KEPT_COLUMNS)"
```

If this raises `No module named 'kda'`, the clone in step 2 did not succeed — check its
output rather than continuing.

**5. Run the reduction.**

```python
!python -m kda.features.mastery.reduce_cli \
    "/content/drive/MyDrive/Junyi/junyi_ProblemLog_original.csv" \
    "/content/drive/MyDrive/Junyi/junyi_problem_log.parquet"
```

Expect it to take some minutes: it streams the file a million rows at a time, so memory
stays flat regardless of the input size.

It prints the row count, the distinct user and exercise counts, both file sizes, and the
SHA-256 of the source and the output. It also writes `junyi_problem_log.report.json` beside
the Parquet, which additionally records the commit that produced it. **Keep that file** —
it is what ties a later result to an exact input.

## Back on the development machine

Download `junyi_problem_log.parquet` and its `.report.json` from Drive into
`backend/data/raw/` (which is git-ignored), then confirm the file survived the trip:

```bash
cd backend
python -c "
import json, hashlib, pathlib
p = pathlib.Path('data/raw/junyi_problem_log.parquet')
r = json.loads(pathlib.Path('data/raw/junyi_problem_log.report.json').read_text())
h = hashlib.sha256(p.read_bytes()).hexdigest()
print('matches report:', h == r['destination_sha256'])
print('rows:', r['rows_read'], 'users:', r['distinct_users'], 'exercises:', r['distinct_exercises'])
"
```

If the checksum does not match, the download was truncated. Fetch it again rather than
proceeding — a partial Parquet will read without complaint and quietly give you fewer rows.

## What the reduction does and does not do

It keeps `user_id`, `exercise`, `correct`, `time_done` and `problem_number`, and discards
the other twelve columns.

**It drops no rows.** Filtering — the data floor of roughly fifty students and fifteen
opportunities per component, or any exclusion of retired exercises — happens later, in
version-controlled code, so those decisions stay visible and arguable. A filter applied
during reduction would be invisible in the artifact and impossible to audit afterwards.

It refuses the file rather than guessing if `correct` holds a value that is neither true nor
false, if a row has no `user_id` or no `exercise`, or if any of the five columns is absent.
Every mastery estimate in the system rests on that column meaning what this assumes.
