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
import { AskModel } from "@shared/ui/AskModel";
import { Explain } from "@shared/ui/Explain";
import { cx } from "@shared/lib/cx";

import styles from "./GapReport.module.css";

export interface GapReportProps {
  readonly trace: Trace;
}

function verdictOf(mastered: boolean): string {
  return mastered ? "they know it" : "not learned yet";
}

/**
 * What a discriminability figure means, said rather than symbolised.
 *
 * `d=0.58` was on screen before. It is the gap between how often someone who knows a concept
 * answers correctly and how often someone who does not - the number the BKT literature works
 * in, and nothing at all to a teacher. The bands below are the reading; the exact figure stays
 * available on hover for anyone who wants it.
 */
function weaknessOf(discriminability: number): string {
  if (discriminability < 0.35) {
    return "Someone who has not learned this answers correctly almost as often as someone who has, so this verdict is barely better than a guess.";
  }
  return "The questions here only partly separate having learned it from guessing, so treat this as a suggestion rather than a finding.";
}

/** The estimate at the named gap, so the model is given it rather than left to infer one. */
function gapPosterior(trace: Trace): string {
  const step = trace.steps.find((candidate) => candidate.componentId === trace.gapComponentId);
  return step === undefined ? "not recorded" : `${(step.posterior * 100).toFixed(0)}%`;
}

function separationTitle(discriminability: number): string {
  const points = (discriminability * 100).toFixed(0);
  return `Knowing this concept makes a learner ${points} percentage points more likely to answer correctly. Below 60 is treated as too little to rely on.`;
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

      {gap === null ? null : (
        <AskModel
          topic="gap"
          label="What does this mean for teaching?"
          /* Labels are spelled out rather than abbreviated. "counts as learned above: 95%"
             was read by a model as "95% of the concepts are learned", which is a different
             claim entirely and one it then stated as fact. A label that can be misread beside
             a measured figure is a label that will be. */
          facts={{
            "concept to teach": gap,
            "concept the learner failed": trace.failedComponentId,
            "number of concepts checked during the walk": String(trace.visited),
            "mastery threshold, meaning an estimate at or above this counts as learned": `${(trace.threshold * 100).toFixed(0)}%`,
            "estimate at the concept to teach": gapPosterior(trace),
            "verdicts resting on weak evidence": String(trace.weakVerdicts),
            "is the answer itself weakly evidenced": trace.gapIsWeak ? "yes" : "no",
          }}
        />
      )}

      <h4 className={styles.stepsHeading}>
        The walk, in order · {trace.visited} concept{trace.visited === 1 ? "" : "s"} · counts as
        learned above {(trace.threshold * 100).toFixed(0)}%
      </h4>

      <ol className={styles.steps}>
        {trace.steps.map((step) => (
          <li
            key={step.componentId}
            className={cx(styles.step, step.componentId === gap && styles.stepGap)}
            style={{ marginLeft: `${(Math.min(step.depth, 6) * 0.55).toFixed(2)}rem` }}
          >
            <code className={styles.stepName}>{step.componentId}</code>

            {/* One sentence rather than four chips. "32%" and a chip reading "does not" left
                the reader to supply both the noun and the verb. */}
            <p className={styles.reading}>
              <strong className="tabular">{(step.posterior * 100).toFixed(0)}%</strong> likely to
              have learned it — <span className={styles.verdict}>{verdictOf(step.mastered)}</span>
            </p>

            <span className={styles.meter} aria-hidden="true">
              <span
                className={cx(styles.meterFill, step.mastered && styles.meterFillPassed)}
                style={{ width: `${(step.posterior * 100).toFixed(1)}%` }}
              />
              <span
                className={styles.meterThreshold}
                style={{ left: `${(trace.threshold * 100).toFixed(1)}%` }}
              />
            </span>

            {step.weak ? (
              <p className={styles.why} title={separationTitle(step.discriminability)}>
                {weaknessOf(step.discriminability)}
              </p>
            ) : null}

            {step.evidence === "pooled" ? (
              <p className={styles.why}>
                Judged on an average across the graph, because this concept had too little data
                of its own.
              </p>
            ) : null}
          </li>
        ))}
      </ol>
    </section>
  );
}
