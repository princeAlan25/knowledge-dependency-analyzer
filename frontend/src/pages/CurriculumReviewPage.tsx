/**
 * A teacher works through the suggested orderings, one at a time.
 *
 * One at a time rather than a table of everything: each answer is a judgement that deserves
 * the question in front of it, and a dense grid invites clicking down a column.
 *
 * Answers save as they are given. An afternoon's work should not depend on remembering to
 * press submit at the end.
 *
 * The name is asked for first and nothing else appears until it is given. Answers are recorded
 * against whoever gave them — that is what lets two teachers be compared, and an afternoon
 * recorded under a blank name is an afternoon that cannot be used.
 */

import { useCallback, useEffect, useMemo, useState } from "react";

import { AgreementPanel } from "@features/curriculum-review/AgreementPanel";
import { EdgeCard } from "@features/curriculum-review/EdgeCard";
import { RemovedEdges } from "@features/curriculum-review/RemovedEdges";
import {
  ApiError,
  fetchAgreement,
  fetchCandidate,
  fetchReviews,
  recordReview,
} from "@shared/api/client";
import type { Agreement, Candidate, Review, Verdict } from "@shared/api/contracts";
import { Card } from "@shared/ui/Card";
import { Guidance } from "@shared/ui/Explain";

import styles from "./CurriculumReviewPage.module.css";

const SUB_DOMAIN = "linear_equations";

export function CurriculumReviewPage() {
  const [reviewer, setReviewer] = useState("");
  const [pendingName, setPendingName] = useState("");
  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [agreement, setAgreement] = useState<Agreement | null>(null);
  const [index, setIndex] = useState(0);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    Promise.all([
      fetchCandidate(SUB_DOMAIN),
      fetchReviews(SUB_DOMAIN),
      fetchAgreement(SUB_DOMAIN),
    ])
      .then(([loaded, existing, stats]) => {
        setCandidate(loaded);
        setReviews(existing);
        setAgreement(stats);
      })
      .catch((cause: unknown) => {
        setError(
          cause instanceof ApiError
            ? cause.message
            : "Could not reach the API. Is the backend running?",
        );
      });
  }, []);

  const nameOf = useMemo(() => {
    const names = new Map(candidate?.concepts.map((c) => [c.conceptId, c.displayName]));
    return (conceptId: string) => names.get(conceptId) ?? conceptId.replace(/_/g, " ");
  }, [candidate]);

  const mine = useMemo(
    () => reviews.filter((review) => review.reviewer === reviewer),
    [reviews, reviewer],
  );
  const answered = useMemo(
    () => new Set(mine.map((r) => `${r.prerequisiteId}->${r.dependentId}`)),
    [mine],
  );
  const verdictFor = useCallback(
    (prerequisiteId: string, dependentId: string): Verdict | null =>
      mine.find((r) => r.prerequisiteId === prerequisiteId && r.dependentId === dependentId)
        ?.verdict ?? null,
    [mine],
  );

  const edges = candidate?.edges ?? [];
  const current = edges[index];

  const submit = useCallback(
    async (verdict: Verdict) => {
      if (!current || reviewer === "") return;
      setBusy(true);
      setError(null);
      try {
        const saved = await recordReview(SUB_DOMAIN, {
          reviewer,
          prerequisiteId: current.prerequisiteId,
          dependentId: current.dependentId,
          verdict,
          note,
        });
        setReviews((existing) => [
          ...existing.filter(
            (r) =>
              !(
                r.reviewer === saved.reviewer &&
                r.prerequisiteId === saved.prerequisiteId &&
                r.dependentId === saved.dependentId
              ),
          ),
          saved,
        ]);
        setAgreement(await fetchAgreement(SUB_DOMAIN));
        setNote("");
        setIndex((at) => Math.min(at + 1, edges.length - 1));
      } catch (cause: unknown) {
        setError(
          cause instanceof ApiError ? cause.message : "That answer was not saved. Try again.",
        );
      } finally {
        setBusy(false);
      }
    },
    [current, reviewer, note, edges.length],
  );

  if (error !== null && candidate === null) {
    return (
      <Card title="Nothing to check">
        <p className={styles.prose}>{error}</p>
      </Card>
    );
  }

  if (candidate === null) {
    return (
      <Card title="Loading">
        <p className={styles.prose}>Fetching the suggestions…</p>
      </Card>
    );
  }

  if (reviewer === "") {
    return (
      <>
        <Guidance>
          A computer has suggested which topics need to be learned before which others. You are
          going to say, for each one, whether it is right. There are {edges.length} to look at,
          you can stop whenever you like, and each answer saves as you give it.
        </Guidance>

        <Card title="Before you start">
          <form
            className={styles.nameForm}
            onSubmit={(event) => {
              event.preventDefault();
              if (pendingName.trim() !== "") setReviewer(pendingName.trim());
            }}
          >
            <label className={styles.field}>
              <span>Your name</span>
              <input
                value={pendingName}
                placeholder="e.g. Dr Uwase"
                onChange={(event) => {
                  setPendingName(event.target.value);
                }}
                required
                autoFocus
              />
            </label>
            <button type="submit" className={styles.primary} disabled={pendingName.trim() === ""}>
              Start checking
            </button>
          </form>
          <p className={styles.why}>
            Your answers are recorded under this name. That is what makes it possible to compare
            two teachers later, and it is how you can come back and continue where you stopped.
          </p>
        </Card>
      </>
    );
  }

  const progress = edges.length === 0 ? 0 : (answered.size / edges.length) * 100;

  return (
    <>
      <div className={styles.progressBar}>
        <div className={styles.progressText}>
          <strong>{answered.size}</strong> of {edges.length} checked by {reviewer}
          {answered.size > 0 ? <span className={styles.saved}> · saved automatically</span> : null}
        </div>
        <div
          className={styles.track}
          role="progressbar"
          aria-valuenow={Math.round(progress)}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="How much you have checked"
        >
          <div className={styles.fill} style={{ width: `${progress.toFixed(1)}%` }} />
        </div>
      </div>

      {error !== null ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      <div className={styles.layout}>
        <section className={styles.task} aria-label="Suggestion being checked">
          {edges.length === 0 ? (
            <Card title="Nothing to check">
              <p className={styles.prose}>
                There are no suggestions here. Either none were recorded, or every one was
                dropped for contradicting itself or making a loop.
              </p>
            </Card>
          ) : current ? (
            <>
              <p className={styles.counter}>
                Suggestion {index + 1} of {edges.length}
                {answered.has(`${current.prerequisiteId}->${current.dependentId}`) ? (
                  <span className={styles.done}>you have answered this one</span>
                ) : null}
              </p>

              <EdgeCard
                edge={current}
                nameOf={nameOf}
                verdict={verdictFor(current.prerequisiteId, current.dependentId)}
                note={note}
                busy={busy}
                onVerdict={(verdict) => {
                  void submit(verdict);
                }}
                onNote={setNote}
              />

              <div className={styles.paging}>
                <button
                  type="button"
                  disabled={index === 0}
                  onClick={() => {
                    setIndex((at) => at - 1);
                    setNote("");
                  }}
                >
                  ← Back
                </button>
                <button
                  type="button"
                  disabled={index >= edges.length - 1}
                  onClick={() => {
                    setIndex((at) => at + 1);
                    setNote("");
                  }}
                >
                  Not sure — skip →
                </button>
              </div>

              <p className={styles.skipNote}>
                Skipping is fine. Anything you do not answer is counted as unanswered rather
                than as agreement, so it will not be mistaken for your approval.
              </p>
            </>
          ) : null}

          <RemovedEdges removed={candidate.removed} nameOf={nameOf} />
        </section>

        <aside className={styles.stats} aria-label="How your answers add up">
          <AgreementPanel agreement={agreement} />
          <p className={styles.source}>
            <strong>Where these topics come from</strong>
            <span>{candidate.source}</span>
          </p>
        </aside>
      </div>
    </>
  );
}
