/**
 * Where the walk actually stopped, when it did not stop on the right concept.
 *
 * The headline rate says how often the tracer was exactly right. This says how it was wrong,
 * which is the more useful finding: stopping one concept too late is a different failure from
 * never naming a gap at all, and only one of them points at the traversal.
 *
 * Magnitude across a handful of named outcomes, so bars in one hue — these are counts of the
 * same thing, not five identities, and colouring them separately would imply a distinction the
 * data does not carry. The label and the count are always present, so nothing rests on length.
 */

import type { BudgetPoint } from "@shared/api/contracts";

import styles from "./VerdictBreakdown.module.css";

export interface VerdictBreakdownProps {
  readonly point: BudgetPoint;
}

/**
 * The artifact's keys, in plain language and in a fixed order.
 *
 * Fixed rather than sorted by count, so the same outcome sits in the same place across runs
 * and a reader comparing two budgets is not re-reading the axis each time.
 */
const VERDICTS: readonly { readonly key: string; readonly label: string; readonly gloss: string }[] =
  [
    { key: "exact", label: "Exactly the missing concept", gloss: "the answer we wanted" },
    {
      key: "later_than_gap",
      label: "Stopped too late",
      gloss: "named a concept the learner meets after the real gap",
    },
    {
      key: "earlier_than_gap",
      label: "Stopped too early",
      gloss: "walked past the real gap and blamed something further back",
    },
    {
      key: "no_gap_named",
      label: "Named nothing",
      gloss: "every concept it checked looked already learned",
    },
    {
      key: "off_path",
      label: "Off the path",
      gloss: "stopped on a concept that is not an ancestor of the real gap",
    },
  ];

export function VerdictBreakdown({ point }: VerdictBreakdownProps) {
  const { verdicts, gapParametersByVerdict } = point;

  if (verdicts === null) {
    return (
      <p className={styles.absent}>
        This run did not record what happened in the trials that missed.
      </p>
    );
  }

  const total = Object.values(verdicts).reduce((sum, count) => sum + count, 0);

  return (
    <div className={styles.wrapper}>
      <ul className={styles.list}>
        {VERDICTS.filter((verdict) => verdict.key in verdicts).map((verdict) => {
          const count = verdicts[verdict.key] ?? 0;
          const share = total === 0 ? 0 : count / total;
          const parameters = gapParametersByVerdict?.[verdict.key];
          return (
            <li key={verdict.key} className={styles.row}>
              <div className={styles.head}>
                <span className={styles.label}>{verdict.label}</span>
                <span className={styles.count}>
                  <strong className="tabular">{count}</strong> of {total}
                </span>
              </div>
              <div className={styles.track}>
                <div className={styles.fill} style={{ width: `${(share * 100).toFixed(1)}%` }} />
              </div>
              <p className={styles.gloss}>
                {verdict.gloss}
                {parameters === undefined ? null : (
                  <>
                    {" — "}the real gap in these trials had a guess rate of{" "}
                    <strong className="tabular">{parameters.guesses.toFixed(2)}</strong>
                  </>
                )}
              </p>
            </li>
          );
        })}
      </ul>

      {gapParametersByVerdict === null ? null : (
        <p className={styles.reading}>
          A guess rate is how often a learner who does not know a concept still answers it
          correctly. Where it is high, a correct answer is weak evidence of mastery, so the walk
          cannot tell a learner who knows the concept from one who was lucky. Comparing the
          guess rates above says whether the misses come from the traversal or from the fitted
          parameters it has to work with.
        </p>
      )}
    </div>
  );
}
