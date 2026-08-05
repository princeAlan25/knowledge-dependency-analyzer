/**
 * One headline number.
 *
 * A stat tile rather than a one-bar chart: a single current value is not a chart's job. The
 * value uses proportional figures because it stands alone; only columns need tabular.
 *
 * `note` is plain context — this dashboard has no week-over-week deltas to report, and
 * inventing an arrow would be inventing a comparison.
 */

import { cx } from "@shared/lib/cx";

import styles from "./StatTile.module.css";

export type TileTone = "neutral" | "good" | "warning" | "critical";

export interface StatTileProps {
  readonly label: string;
  readonly value: string;
  readonly note?: string;
  readonly tone?: TileTone;
  readonly title?: string;
}

const TONE_CLASS: Record<TileTone, string | undefined> = {
  neutral: undefined,
  good: styles.good,
  warning: styles.warning,
  critical: styles.critical,
};

export function StatTile({ label, value, note, tone = "neutral", title }: StatTileProps) {
  return (
    <article className={styles.tile} title={title}>
      <p className={styles.label}>{label}</p>
      <p className={cx(styles.value, TONE_CLASS[tone])}>{value}</p>
      {note !== undefined ? <p className={styles.note}>{note}</p> : null}
    </article>
  );
}
