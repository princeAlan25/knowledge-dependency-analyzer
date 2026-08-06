/**
 * Everything the language model did, made inspectable without a terminal.
 *
 * The model's contribution is the project's novelty claim and it was only visible as a review
 * queue: a lecturer saw one relation at a time and nobody could see the run as a whole. This
 * shows the shape of it — how much of the sub-domain was actually asked, which models
 * answered, how confident they were, what refinement removed and why.
 *
 * It deliberately does not offer a button to run a sweep. Six hundred and fifty calls take
 * around forty minutes, which cannot happen inside a web request, and making it happen would
 * need the background job machinery the charter rules out. Generation stays a deliberate,
 * recorded act with the model and prompt version pinned in the file, which is what lets the
 * write-up say exactly what produced its numbers. The command is shown instead.
 */

import { useEffect, useMemo, useState } from "react";

import { fetchCandidate, fetchReviews } from "@shared/api/client";
import type { Candidate, Review } from "@shared/api/contracts";
import { cx } from "@shared/lib/cx";
import { Badge } from "@shared/ui/Badge";
import { Card } from "@shared/ui/Card";
import { Explain, Guidance } from "@shared/ui/Explain";
import { StatTile } from "@shared/ui/StatTile";

import styles from "./CurriculumPage.module.css";

const SUB_DOMAIN = "linear_equations";

/** Buckets chosen to read as words, not as an even split of the number line. */
const BANDS = [
  { floor: 0.9, label: "very sure" },
  { floor: 0.75, label: "fairly sure" },
  { floor: 0.6, label: "unsure" },
  { floor: 0, label: "very unsure" },
] as const;

export function CurriculumPage() {
  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [reviews, setReviews] = useState<readonly Review[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchCandidate(SUB_DOMAIN)
      .then(setCandidate)
      .catch(() => {
        setError(
          "Nothing has been imported for this sub-domain yet. Run a sweep and import it first.",
        );
      });
    fetchReviews(SUB_DOMAIN)
      .then(setReviews)
      .catch(() => {
        setReviews([]);
      });
  }, []);

  const bands = useMemo(() => {
    if (candidate === null) return [];
    return BANDS.map((band, index) => {
      const above = BANDS[index - 1];
      const ceiling = above === undefined ? 1.01 : above.floor;
      const count = candidate.edges.filter(
        (edge) => edge.confidence >= band.floor && edge.confidence < ceiling,
      ).length;
      return { ...band, count };
    });
  }, [candidate]);

  if (error !== null) {
    return (
      <Card title="No candidate yet">
        <p className={styles.prose}>{error}</p>
      </Card>
    );
  }

  if (candidate === null) {
    return (
      <Card title="Loading">
        <p className={styles.prose}>Reading the stored candidate…</p>
      </Card>
    );
  }

  const models = new Map<string, number>();
  for (const edge of candidate.edges) {
    models.set(edge.provenance.model, (models.get(edge.provenance.model) ?? 0) + 1);
  }
  const judged = new Set(
    reviews.map((review) => `${review.prerequisiteId}->${review.dependentId}`),
  );
  const widest = Math.max(1, ...bands.map((band) => band.count));

  return (
    <>
      <Guidance>
        A language model was asked, for every possible pair of concepts in this part of the
        syllabus, whether one has to be learned before the other. This page shows what it said.
        None of it counts as evidence until a teacher has checked it.
      </Guidance>

      <div className={styles.tiles}>
        <StatTile
          label="Concepts in this topic"
          value={candidate.concepts.length.toLocaleString()}
          note="taken from the REB syllabus"
        />
        <StatTile
          label="Relations it suggested"
          value={candidate.edges.length.toLocaleString()}
          note={`out of ${(candidate.concepts.length * (candidate.concepts.length - 1)).toLocaleString()} pairs asked`}
        />
        <StatTile
          label="Suggestions it dropped"
          value={candidate.removed.length.toLocaleString()}
          note="contradicted itself or made a loop"
          tone={candidate.removed.length > 0 ? "warning" : "neutral"}
        />
        <StatTile
          label="Checked by a teacher"
          value={`${judged.size.toLocaleString()} / ${candidate.edges.length.toLocaleString()}`}
          tone={judged.size === 0 ? "warning" : "good"}
          note={judged.size === 0 ? "none yet — this is the missing piece" : "keep going"}
        />
      </div>

      <div className={styles.split}>
        <Card
          title="How sure the computer was"
          subtitle="Across every relation it suggested"
        >
          <ul className={styles.bands}>
            {bands.map((band) => (
              <li key={band.label} className={styles.band}>
                <span className={styles.bandLabel}>{band.label}</span>
                <span className={styles.bandTrack}>
                  <span
                    className={styles.bandFill}
                    style={{ width: `${((band.count / widest) * 100).toFixed(1)}%` }}
                  />
                </span>
                <span className={cx(styles.bandCount, "tabular")}>{band.count}</span>
              </li>
            ))}
          </ul>
          <p className={styles.note}>
            A computer being sure is not the same as it being right — that is exactly what the
            teacher&rsquo;s check is for.
          </p>
        </Card>

        <Card title="Which model answered" subtitle="Recorded per answer, not assumed">
          <ul className={styles.models}>
            {[...models.entries()]
              .sort((a, b) => b[1] - a[1])
              .map(([model, count]) => (
                <li key={model}>
                  <code>{model}</code>
                  <span className={cx(styles.modelCount, "tabular")}>{count}</span>
                </li>
              ))}
          </ul>
          <p className={styles.note}>
            The gateway can route each question to a different model, so what actually answered
            is recorded rather than the name that was requested.
          </p>
        </Card>
      </div>

      {candidate.removed.length > 0 ? (
        <Card
          title="What was dropped, and why"
          subtitle="Kept visible so nothing is quietly tidied away before a teacher sees it"
        >
          <ul className={styles.removed}>
            {candidate.removed.map((edge) => (
              <li key={`${edge.prerequisiteId}->${edge.dependentId}`}>
                <span className={styles.removedPair}>
                  <code>{edge.prerequisiteId.replace(/_/g, " ")}</code>
                  <span className={styles.arrow}>before</span>
                  <code>{edge.dependentId.replace(/_/g, " ")}</code>
                </span>
                <Badge tone="warning">
                  {edge.reason === "cycle_broken" ? "made a loop" : "contradicted itself"}
                </Badge>
                <span className={styles.removedDetail}>{edge.detail}</span>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}

      <Card title="Extending the sweep" subtitle="Run from a terminal, on purpose">
        <p className={styles.prose}>
          There is no button for this. A full sweep is hundreds of calls over roughly forty
          minutes, which cannot happen while a page waits, and a run needs to stay a deliberate
          act with the model and question version recorded — that is what lets the write-up say
          exactly what produced its numbers. It resumes where it stopped, so an interrupted run
          costs nothing already paid for.
        </p>
        <pre className={styles.command}>
{`export KDA_LLM_MODEL=auto/cheap
cd backend
uv run python -m kda.features.curriculum_authoring.generate_cli \\
    --concepts ../docs/curriculum/linear-equations-s1-s2.txt \\
    --proposals ../docs/curriculum/linear-equations-proposals.jsonl \\
    --sub-domain linear_equations`}
        </pre>
        <p className={styles.note}>
          Then import it, and the <a href="#/review">review screen</a> picks it up. Anything the
          model could not be read on stays unanswered rather than being guessed, which is why{" "}
          <Explain term="coverage">coverage</Explain> can be below 100%.
        </p>
      </Card>
    </>
  );
}
