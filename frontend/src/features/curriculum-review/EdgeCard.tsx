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

const CHOICES: { verdict: Verdict; label: string; hint: string }[] = [
  { verdict: "accept", label: "Accept", hint: "The relation holds as proposed" },
  { verdict: "reverse", label: "Reverse", hint: "It holds, but the other way round" },
  { verdict: "reject", label: "Reject", hint: "No prerequisite relation, either way" },
];

export function EdgeCard({ edge, nameOf, verdict, note, busy, onVerdict, onNote }: EdgeCardProps) {
  const [showRaw, setShowRaw] = useState(false);

  return (
    <article className={styles.card} aria-label="Proposed prerequisite relation">
      <p className={styles.claim}>
        <strong>{nameOf(edge.prerequisiteId)}</strong>
        <span className={styles.arrow} aria-label="is a prerequisite for">
          must come before
        </span>
        <strong>{nameOf(edge.dependentId)}</strong>
      </p>

      <dl className={styles.provenance}>
        <div>
          <dt>Confidence</dt>
          <dd className={styles.number}>{edge.confidence.toFixed(2)}</dd>
        </div>
        <div>
          <dt>Model</dt>
          <dd>
            <code>{edge.provenance.model}</code>
          </dd>
        </div>
        <div>
          <dt>Prompt</dt>
          <dd>
            <code>{edge.provenance.promptVersion}</code>, temp{" "}
            {edge.provenance.temperature.toFixed(1)}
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
        {showRaw ? "Hide" : "Show"} what the model actually returned
      </button>
      {showRaw ? <pre className={styles.raw}>{edge.provenance.rawResponse}</pre> : null}

      <div className={styles.choices} role="group" aria-label="Your verdict">
        {CHOICES.map((choice) => (
          <button
            key={choice.verdict}
            type="button"
            title={choice.hint}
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
            {choice.label}
          </button>
        ))}
      </div>

      <label className={styles.noteField}>
        <span>Note (optional)</span>
        <textarea
          value={note}
          rows={2}
          placeholder="Why, in your own words. Recorded with your verdict."
          onChange={(event) => {
            onNote(event.target.value);
          }}
        />
      </label>
    </article>
  );
}
