/**
 * A legend, because a colour nobody can decode is decoration.
 *
 * The scale is shown as a strip rather than five separate swatches, since that is what it is:
 * one continuous reading, not five categories. The two entries beneath it are the ones that
 * earn their place - never-assessed, without which a reader takes an unknown for a bad result,
 * and the gap, which is the answer the whole screen exists to produce.
 */

import { cx } from "@shared/lib/cx";

import styles from "./Legend.module.css";

const STEPS = [styles.step1, styles.step2, styles.step3, styles.step4, styles.step5];

export function Legend() {
  return (
    <div className={styles.legend}>
      <div className={styles.scale}>
        <span className={styles.scaleEnd}>not learned</span>
        <span className={styles.strip} aria-hidden="true">
          {STEPS.map((step, index) => (
            <span key={index} className={cx(styles.stripStep, step)} />
          ))}
        </span>
        <span className={styles.scaleEnd}>learned, above 95%</span>
      </div>

      <ul className={styles.entries}>
        <li>
          <span className={cx(styles.swatch, styles.unassessed)} aria-hidden="true" />
          Not assessed — no evidence for this learner, which is not the same as a low score
        </li>
        <li>
          <span className={cx(styles.swatch, styles.gap)} aria-hidden="true" />
          The gap the tracer named
        </li>
        <li>
          <span className={styles.weak} aria-hidden="true">
            ?
          </span>
          Evidence too weak to settle the question — see the trace log
        </li>
      </ul>
    </div>
  );
}
