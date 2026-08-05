/**
 * What the language model proposed for a curriculum, and how far the expert review has got.
 *
 * On the dashboard because it is otherwise invisible: the review screen exists but nothing
 * points at it, so the model's contribution looks like it is not part of the system. Every
 * figure is read from the stored candidate, and the card says plainly when a sub-domain has
 * not been imported rather than rendering an empty frame.
 */

import { useEffect, useState } from "react";

import { fetchCandidate, fetchReviews } from "@shared/api/client";
import type { Candidate, Review } from "@shared/api/contracts";
import { Badge } from "@shared/ui/Badge";
import { Card } from "@shared/ui/Card";

import styles from "./CurriculumStatus.module.css";

export interface CurriculumStatusProps {
  readonly subDomain: string;
}

export function CurriculumStatus({ subDomain }: CurriculumStatusProps) {
  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [reviews, setReviews] = useState<readonly Review[]>([]);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    fetchCandidate(subDomain)
      .then(setCandidate)
      .catch(() => {
        setMissing(true);
      });
    fetchReviews(subDomain)
      .then(setReviews)
      .catch(() => {
        setReviews([]);
      });
  }, [subDomain]);

  if (missing) {
    return (
      <Card title="Curriculum from a language model">
        <p className={styles.empty}>
          Nothing has been imported for <code>{subDomain}</code> yet. A candidate appears here
          once a model has been asked about the concepts and the result imported.
        </p>
      </Card>
    );
  }

  if (candidate === null) {
    return (
      <Card title="Curriculum from a language model">
        <p className={styles.empty}>Loading…</p>
      </Card>
    );
  }

  const reviewers = new Set(reviews.map((review) => review.reviewer));
  const judged = new Set(reviews.map((review) => `${review.prerequisiteId}->${review.dependentId}`));
  const models = new Set(candidate.edges.map((edge) => edge.provenance.model));
  const progress =
    candidate.edges.length === 0 ? 0 : (judged.size / candidate.edges.length) * 100;

  return (
    <Card
      title="Curriculum from a language model"
      subtitle={`${subDomain.replace(/_/g, " ")} — proposed relations awaiting expert judgement`}
      action={
        reviewers.size === 0 ? (
          <Badge tone="warning">not yet reviewed</Badge>
        ) : (
          <Badge tone="accent">
            {`${reviewers.size.toString()} reviewer${reviewers.size === 1 ? "" : "s"}`}
          </Badge>
        )
      }
    >
      <dl className={styles.facts}>
        <div>
          <dt>Concepts</dt>
          <dd className="tabular">{candidate.concepts.length}</dd>
        </div>
        <div>
          <dt>Relations proposed</dt>
          <dd className="tabular">{candidate.edges.length}</dd>
        </div>
        <div>
          <dt>Removed as contradictory or cyclic</dt>
          <dd className="tabular">{candidate.removed.length}</dd>
        </div>
        <div>
          <dt>Answered by</dt>
          <dd className={styles.models}>
            {models.size === 1 ? [...models][0] : `${models.size.toString()} different models`}
          </dd>
        </div>
      </dl>

      <div className={styles.progressRow}>
        <div
          className={styles.track}
          role="progressbar"
          aria-valuenow={Math.round(progress)}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Share of proposed relations an expert has judged"
        >
          <div className={styles.fill} style={{ width: `${progress.toFixed(1)}%` }} />
        </div>
        <p className={styles.progressLabel}>
          {judged.size} of {candidate.edges.length} judged
        </p>
      </div>

      <p className={styles.note}>
        These relations were proposed by a language model and are not evidence until an expert
        has judged them. <a href="#/review">Open the review screen</a> to work through them.
      </p>
    </Card>
  );
}
