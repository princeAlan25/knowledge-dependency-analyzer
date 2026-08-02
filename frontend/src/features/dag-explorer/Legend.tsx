/**
 * A legend, because a colour nobody can decode is decoration.
 *
 * The unassessed entry is the one that earns its place: without it a reader assumes a pale
 * node means something bad rather than something unknown.
 */

import { cx } from "@shared/lib/cx";

import styles from "./Legend.module.css";

const ENTRIES = [
  { className: styles.mastered, label: "Mastered" },
  { className: styles.notMastered, label: "Not mastered" },
  { className: styles.unassessed, label: "Not assessed — no evidence for this learner" },
  { className: styles.gap, label: "The gap the tracer named" },
] as const;

export function Legend() {
  return (
    <ul className={styles.legend}>
      {ENTRIES.map((entry) => (
        <li key={entry.label}>
          <span className={cx(styles.swatch, entry.className)} aria-hidden="true" />
          {entry.label}
        </li>
      ))}
      <li>
        <span className={styles.weak} aria-hidden="true">
          ?
        </span>
        Evidence too weak to settle the question — see the trace log
      </li>
    </ul>
  );
}
