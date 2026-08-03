/**
 * A lecturer works through the candidate relations, one at a time.
 *
 * One at a time rather than a table of everything: each verdict is a judgement that deserves
 * the model's confidence and raw answer in front of it, and a dense grid invites clicking down
 * a column. Progress and the running statistics sit alongside, so the reviewer can see how far
 * in they are and what their answers add up to without leaving the task.
 *
 * Verdicts save as they are given. A lecturer's afternoon should not depend on remembering to
 * press submit at the end.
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

import styles from "./CurriculumReviewPage.module.css";

const DEFAULT_SUB_DOMAIN = "linear_equations";

export function CurriculumReviewPage() {
  const [subDomain, setSubDomain] = useState(DEFAULT_SUB_DOMAIN);
  const [reviewer, setReviewer] = useState("");
  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [agreement, setAgreement] = useState<Agreement | null>(null);
  const [index, setIndex] = useState(0);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [loaded, existing, stats] = await Promise.all([
        fetchCandidate(subDomain),
        fetchReviews(subDomain),
        fetchAgreement(subDomain),
      ]);
      setCandidate(loaded);
      setReviews(existing);
      setAgreement(stats);
      setIndex(0);
    } catch (cause: unknown) {
      setCandidate(null);
      setError(
        cause instanceof ApiError
          ? cause.message
          : "Could not reach the API. Is the backend running?",
      );
    }
  }, [subDomain]);

  useEffect(() => {
    void load();
  }, [load]);

  const nameOf = useMemo(() => {
    const names = new Map(candidate?.concepts.map((c) => [c.conceptId, c.displayName]));
    return (conceptId: string) => names.get(conceptId) ?? conceptId;
  }, [candidate]);

  const mine = useMemo(
    () => reviews.filter((review) => review.reviewer === reviewer),
    [reviews, reviewer],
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
      if (!current || reviewer.trim() === "") return;
      setBusy(true);
      setError(null);
      try {
        const saved = await recordReview(subDomain, {
          reviewer: reviewer.trim(),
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
        setAgreement(await fetchAgreement(subDomain));
        setNote("");
        setIndex((at) => Math.min(at + 1, edges.length - 1));
      } catch (cause: unknown) {
        setError(cause instanceof ApiError ? cause.message : "That verdict was not saved.");
      } finally {
        setBusy(false);
      }
    },
    [current, reviewer, subDomain, note, edges.length],
  );

  const reviewedCount = mine.length;

  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <h1 className={styles.title}>Curriculum review</h1>
        <p className={styles.subtitle}>
          Judge each relation a model proposed between concepts in this sub-domain. Your
          verdicts are the evidence; they save as you give them.
        </p>
      </header>

      <form
        className={styles.controls}
        onSubmit={(event) => {
          event.preventDefault();
          void load();
        }}
      >
        <label className={styles.field}>
          <span>Sub-domain</span>
          <input
            value={subDomain}
            onChange={(event) => {
              setSubDomain(event.target.value);
            }}
            required
          />
        </label>
        <label className={styles.field}>
          <span>Your name</span>
          <input
            value={reviewer}
            placeholder="recorded with every verdict"
            onChange={(event) => {
              setReviewer(event.target.value);
            }}
            required
          />
        </label>
        <button type="submit">Load</button>
      </form>

      {error !== null ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      {candidate !== null ? (
        <>
          <p className={styles.source}>
            <strong>Source:</strong> {candidate.source}
          </p>

          <div className={styles.layout}>
            <section className={styles.task} aria-label="Relation under review">
              {edges.length === 0 ? (
                <p className={styles.empty}>
                  This candidate has no relations to review. Either no proposals were recorded,
                  or every one was removed as contradictory or cyclic.
                </p>
              ) : current ? (
                <>
                  <p className={styles.progress}>
                    Relation {index + 1} of {edges.length}
                    <span className={styles.reviewedCount}>
                      {reviewer.trim() === ""
                        ? "enter your name to record verdicts"
                        : `${String(reviewedCount)} reviewed by you`}
                    </span>
                  </p>

                  <EdgeCard
                    edge={current}
                    nameOf={nameOf}
                    verdict={verdictFor(current.prerequisiteId, current.dependentId)}
                    note={note}
                    busy={busy || reviewer.trim() === ""}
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
                      Previous
                    </button>
                    <button
                      type="button"
                      disabled={index >= edges.length - 1}
                      onClick={() => {
                        setIndex((at) => at + 1);
                        setNote("");
                      }}
                    >
                      Skip
                    </button>
                  </div>
                </>
              ) : null}

              <RemovedEdges removed={candidate.removed} nameOf={nameOf} />
            </section>

            <aside className={styles.stats} aria-label="Agreement so far">
              <AgreementPanel agreement={agreement} />
            </aside>
          </div>
        </>
      ) : null}
    </main>
  );
}
