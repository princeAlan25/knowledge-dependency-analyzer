/**
 * The trace, in words.
 *
 * The graph shows where the walk went; this says why it stopped. A teacher acting on a
 * diagnosis needs the second more than the first, and the charter's case for this system over
 * a deep knowledge-tracing model rests on the halt being explainable — so the reasoning is
 * given the same room as the picture, not tucked into a tooltip.
 *
 * The steps are a list rather than a table. This sits in a narrow column beside the chart, and
 * four columns of concept name, posterior, evidence and verdict do not fit in it: the name
 * pushes the verdict off the edge, which is the column the row is read for. Stacking each step
 * lets the name wrap and keeps its facts on screen.
 */

import type { Trace } from "@shared/api/contracts";
import { Badge } from "@shared/ui/Badge";
import { Explain } from "@shared/ui/Explain";
import { cx } from "@shared/lib/cx";

import styles from "./GapReport.module.css";

export interface GapReportProps {
  readonly trace: Trace;
}

export function GapReport({ trace }: GapReportProps) {
  const gap = trace.gapComponentId;

  return (
    <section className={styles.report} aria-label="Diagnosis">
      <h3 className={styles.heading}>
        {gap === null ? "Nothing missing was found" : "Start teaching here"}
      </h3>

      {gap === null ? (
        <p className={styles.prose}>
          Every concept behind <code className={styles.inline}>{trace.failedComponentId}</code>{" "}
          came back as already learned. This failure is not explained by a missing earlier
          concept.
        </p>
      ) : (
        <>
          <p className={styles.gap}>
            <code>{gap}</code>
          </p>
          <p className={styles.prose}>
            The learner has not mastered this, but has mastered everything it depends on — so
            it is the earliest point where teaching will actually take hold.
          </p>
        </>
      )}

      {trace.gapIsWeak ? (
        <p className={styles.caution}>
          The evidence here cannot settle the question: this concept&rsquo;s{" "}
          <Explain term="weak">questions barely tell knowing from guessing</Explain>. Treat this
          as a suggestion rather than a finding.
        </p>
      ) : null}

      {trace.weakVerdicts > 0 && !trace.gapIsWeak ? (
        <p className={styles.caution}>
          {trace.weakVerdicts} of {trace.visited} concepts along the way were judged on{" "}
          <Explain term="weak">evidence too weak to rely on</Explain>. The answer above is not
          one of them.
        </p>
      ) : null}

      <h4 className={styles.stepsHeading}>
        The walk, in order · {trace.visited} concept{trace.visited === 1 ? "" : "s"} ·{" "}
        <Explain term="threshold">threshold {trace.threshold.toFixed(2)}</Explain>
      </h4>

      <ol className={styles.steps}>
        {trace.steps.map((step) => (
          <li
            key={step.componentId}
            className={cx(styles.step, step.componentId === gap && styles.stepGap)}
            style={{ marginLeft: `${(Math.min(step.depth, 6) * 0.55).toFixed(2)}rem` }}
          >
            <code className={styles.stepName}>{step.componentId}</code>
            <div className={styles.stepFacts}>
              <span className={cx(styles.confidence, "tabular")}>
                {(step.posterior * 100).toFixed(0)}%
              </span>
              <Badge tone={step.mastered ? "good" : "critical"}>
                {step.mastered ? "knows it" : "does not"}
              </Badge>
              {step.weak ? (
                <>
                  <Badge tone="warning">unreliable</Badge>
                  {/* The number stays on the page, not only in the chart's tooltip: a value
                      reachable solely by hovering is not reachable at all for many readers. */}
                  <Explain term="discriminability">
                    <span className={styles.evidence}>d={step.discriminability.toFixed(2)}</span>
                  </Explain>
                </>
              ) : null}
              {step.evidence === "pooled" ? (
                <Explain term="pooled">
                  <span className={styles.evidence}>average data</span>
                </Explain>
              ) : null}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
