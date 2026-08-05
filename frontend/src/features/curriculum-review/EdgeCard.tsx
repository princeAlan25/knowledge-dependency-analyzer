/**
 * One proposal, and everything a lecturer needs to judge it.
 *
 * The provenance is not hidden behind a link. The claim under test is about what a model
 * proposed, so an expert's verdict means nothing unless it is clear what they were shown: the
 * confidence, the model that said it, and the raw answer, which is what distinguishes a firm
 * response from a hedged one the parser flattened into a number.
 */

import { useState } from "react";

import type { CandidateEdge, Verdict } from "@shared/api/contracts";
import { cx } from "@shared/lib/cx";

import styles from "./EdgeCard.module.css";

export interface EdgeCardProps {
  readonly edge: CandidateEdge;
  readonly nameOf: (conceptId: string) => string;
  readonly verdict: Verdict | null;
  readonly note: string;
  readonly busy: boolean;
  readonly onVerdict: (verdict: Verdict) => void;
  readonly onNote: (note: string) => void;
}

/**
 * The three answers, phrased as the question a teacher is actually being asked.
 *
 * "Accept / reverse / reject" is the system's vocabulary. A lecturer is being asked whether
 * one thing has to be taught before another, so each button says what it means for teaching
 * and carries its consequence underneath rather than in a tooltip nobody hovers.
 */
const CHOICES: { verdict: Verdict; label: string; hint: string }[] = [
  { verdict: "accept", label: "Yes, that order", hint: "Correct as written" },
  { verdict: "reverse", label: "No — other way round", hint: "Right pair, wrong direction" },
  { verdict: "reject", label: "Neither needs the other", hint: "Not a prerequisite at all" },
];

function confidenceWords(confidence: number): string {
  if (confidence >= 0.9) return "very sure";
  if (confidence >= 0.75) return "fairly sure";
  if (confidence >= 0.6) return "unsure";
  return "very unsure";
}

export function EdgeCard({ edge, nameOf, verdict, note, busy, onVerdict, onNote }: EdgeCardProps) {
  const [showRaw, setShowRaw] = useState(false);

  return (
    <article className={styles.card} aria-label="Proposed prerequisite relation">
      <p className={styles.question}>Does a student need to learn</p>
      <p className={styles.claim}>
        <strong className={styles.concept}>{nameOf(edge.prerequisiteId)}</strong>
        <span className={styles.arrow}>before they can learn</span>
        <strong className={styles.concept}>{nameOf(edge.dependentId)}</strong>
        <span className={styles.arrow}>?</span>
      </p>

      <div className={styles.choices} role="group" aria-label="Your answer">
        {CHOICES.map((choice) => (
          <button
            key={choice.verdict}
            type="button"
            disabled={busy}
            aria-pressed={verdict === choice.verdict}
            className={cx(
              styles.choice,
              styles[choice.verdict],
              verdict === choice.verdict && styles.chosen,
            )}
            onClick={() => {
              onVerdict(choice.verdict);
            }}
          >
            <span className={styles.choiceLabel}>{choice.label}</span>
            <span className={styles.choiceHint}>{choice.hint}</span>
          </button>
        ))}
      </div>

      <details className={styles.provenanceBlock}>
        <summary className={styles.provenanceSummary}>
          Where this suggestion came from — the computer was{" "}
          <strong>{confidenceWords(edge.confidence)}</strong>
        </summary>
        <dl className={styles.provenance}>
          <div>
            <dt>How sure it was</dt>
            <dd className={styles.number}>
              {(edge.confidence * 100).toFixed(0)}% — {confidenceWords(edge.confidence)}
            </dd>
          </div>
          <div>
            <dt>Which model</dt>
            <dd>
              <code>{edge.provenance.model}</code>
            </dd>
          </div>
          <div>
            <dt>Question version</dt>
            <dd>
              <code>{edge.provenance.promptVersion}</code>
            </dd>
          </div>
        </dl>
        <button
          type="button"
          className={styles.rawToggle}
          onClick={() => {
            setShowRaw((shown) => !shown);
          }}
          aria-expanded={showRaw}
        >
          {showRaw ? "Hide" : "Show"} its exact words
        </button>
        {showRaw ? <pre className={styles.raw}>{edge.provenance.rawResponse}</pre> : null}
        <p className={styles.disclaimer}>
          This is a computer&rsquo;s suggestion, not a fact. Your answer is what counts, and
          how confident it was should not sway you.
        </p>
      </details>

      <label className={styles.noteField}>
        <span>Anything you want to add? (optional)</span>
        <textarea
          value={note}
          rows={2}
          placeholder="In your own words — saved with your answer."
          onChange={(event) => {
            onNote(event.target.value);
          }}
        />
      </label>
    </article>
  );
}
