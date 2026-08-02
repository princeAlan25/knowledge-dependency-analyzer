/**
 * The trace, in words.
 *
 * The graph shows where the walk went; this says why it stopped. A teacher acting on a
 * diagnosis needs the second more than the first, and the charter's case for this system over
 * a deep knowledge-tracing model rests on the halt being explainable — so the reasoning is
 * given the same room as the picture, not tucked into a tooltip.
 */

import type { Trace } from "@shared/api/contracts";

import styles from "./GapReport.module.css";

export interface GapReportProps {
  readonly trace: Trace;
}

export function GapReport({ trace }: GapReportProps) {
  const gap = trace.gapComponentId;

  return (
    <section className={styles.report} aria-label="Diagnosis">
      <h2 className={styles.heading}>
        {gap === null ? "No unmastered prerequisite found" : "Earliest unmastered prerequisite"}
      </h2>

      {gap === null ? (
        <p className={styles.prose}>
          Every prerequisite of <code>{trace.failedComponentId}</code> came back mastered. The
          failure is not explained by a missing prerequisite in this graph.
        </p>
      ) : (
        <p className={styles.prose}>
          <code className={styles.gap}>{gap}</code> — unmastered, with every prerequisite of
          its own mastered. This is the earliest point at which teaching can succeed.
        </p>
      )}

      {trace.gapIsWeak ? (
        <p className={styles.caution}>
          The evidence at this component cannot settle the question. Its fitted guess and slip
          rates leave it barely able to tell mastery from guessing, so treat the diagnosis as a
          suggestion rather than a finding.
        </p>
      ) : null}

      {trace.weakVerdicts > 0 && !trace.gapIsWeak ? (
        <p className={styles.caution}>
          {trace.weakVerdicts} of {trace.visited} verdicts along the way rest on parameters too
          weak to be relied on. The gap itself is not one of them.
        </p>
      ) : null}

      <table className={styles.steps}>
        <caption className={styles.caption}>
          The walk, in order. Threshold {trace.threshold.toFixed(2)}; {trace.visited} components
          visited.
        </caption>
        <thead>
          <tr>
            <th scope="col">Component</th>
            <th scope="col">Posterior</th>
            <th scope="col">Evidence</th>
            <th scope="col">Verdict</th>
          </tr>
        </thead>
        <tbody>
          {trace.steps.map((step) => (
            <tr
              key={step.componentId}
              className={step.componentId === gap ? styles.gapRow : undefined}
            >
              <th scope="row" style={{ paddingLeft: `${String(step.depth * 0.9)}rem` }}>
                <code>{step.componentId}</code>
              </th>
              <td className={styles.number}>{step.posterior.toFixed(4)}</td>
              <td>
                {step.evidence}
                {step.weak ? (
                  <span className={styles.weak} title="Barely distinguishes mastery from guessing">
                    {" "}
                    weak d={step.discriminability.toFixed(2)}
                  </span>
                ) : null}
              </td>
              <td>{step.mastered ? "mastered" : "not mastered"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
