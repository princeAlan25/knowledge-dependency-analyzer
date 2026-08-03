/**
 * What refinement cut before the lecturer saw the candidate.
 *
 * Shown, not hidden. The lecturer is judging what the model proposed, and a stage that quietly
 * tidied the proposals first would have them reviewing the pipeline instead of the model. It is
 * collapsed by default because it is context rather than the task, but it is one click away and
 * every entry says why it went.
 */

import { useState } from "react";

import type { RemovedCandidateEdge } from "@shared/api/contracts";

import styles from "./RemovedEdges.module.css";

export interface RemovedEdgesProps {
  readonly removed: readonly RemovedCandidateEdge[];
  readonly nameOf: (conceptId: string) => string;
}

const REASONS: Record<string, string> = {
  contradicted: "Both directions were proposed; this was the less confident one",
  irreconcilable: "Both directions were proposed with equal confidence, so neither was kept",
  cycle_broken: "Removed to break a cycle, being the weakest relation on it",
};

export function RemovedEdges({ removed, nameOf }: RemovedEdgesProps) {
  const [open, setOpen] = useState(false);

  if (removed.length === 0) {
    return (
      <p className={styles.none}>
        Nothing was removed: the model proposed no contradictions and no cycles.
      </p>
    );
  }

  return (
    <section className={styles.block} aria-label="Removed before review">
      <button
        type="button"
        className={styles.toggle}
        onClick={() => {
          setOpen((shown) => !shown);
        }}
        aria-expanded={open}
      >
        {open ? "Hide" : "Show"} the {removed.length} relation
        {removed.length === 1 ? "" : "s"} removed before this review
      </button>

      {open ? (
        <ul className={styles.list}>
          {removed.map((edge) => (
            <li key={`${edge.prerequisiteId}->${edge.dependentId}`}>
              <p className={styles.claim}>
                {nameOf(edge.prerequisiteId)} <span aria-hidden="true">&rarr;</span>{" "}
                {nameOf(edge.dependentId)}
                <span className={styles.confidence}>at {edge.confidence.toFixed(2)}</span>
              </p>
              <p className={styles.reason}>{REASONS[edge.reason] ?? edge.reason}</p>
              <p className={styles.detail}>{edge.detail}</p>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
