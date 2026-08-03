# Examples

Files here exist so the curriculum bootstrapping pipeline can be run, demonstrated and tested
before real inputs are available. **Nothing in this directory is data, and no number produced
from it may be reported.**

| File | What it is | What it is not |
|---|---|---|
| `example-concepts.txt` | Seven ordinary arithmetic terms, chosen to exercise the code | An extract from the Rwandan CBC syllabus, or any syllabus |
| `example-proposals.jsonl` | Hand-written answers in the recorded-proposal format | Output from any language model |

Both are marked as synthetic in their own contents: the concept list says so on its `# source:`
line, and every proposal records `"model": "synthetic-example"` rather than a model name. That
is deliberate — a reader who encounters either file downstream, without this README, still
learns immediately that it is not evidence.

The real inputs replace them:

- **The concept list** comes from the syllabus, with a citation on its `# source:` line
  identifying the document and section.
- **The proposals** come from a live model adapter, which writes its answers into the same
  JSON Lines format as it receives them, recording the model id, prompt version, temperature,
  seed and the raw response for each.

Run the pipeline against these files with:

```bash
uv run --project backend python -m kda.features.curriculum_authoring.cli \
    --concepts docs/examples/example-concepts.txt \
    --proposals docs/examples/example-proposals.jsonl \
    --sub-domain fractions \
    --reviews docs/examples/example-reviews.jsonl
```
