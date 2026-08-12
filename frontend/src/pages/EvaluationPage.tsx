/**
 * What the system has actually been measured to do.
 *
 * Read-only, and there is no run button. A study is a long, seeded job whose configuration is
 * recorded in the artifact it writes; triggering one from a browser would produce a number
 * with no record of how it was produced, which is the one thing the project's integrity rule
 * forbids. Runs happen in a terminal and this page shows what they left behind.
 *
 * Nothing here is computed from anything else. Every figure is a field in a file under
 * evaluation/results, and a study with no artifact says it has not been measured rather than
 * being left off the page.
 */

import { useEffect, useState } from "react";

import { AucDistribution } from "@features/evaluation/AucDistribution";
import { BudgetCurves } from "@features/evaluation/BudgetCurves";
import { RunProvenanceBlock } from "@features/evaluation/RunProvenanceBlock";
import { VerdictBreakdown } from "@features/evaluation/VerdictBreakdown";
import { fetchEvaluationResults } from "@shared/api/client";
import type {
  EvaluationResults,
  GapLocalisationRun,
  PredictiveAccuracyRun,
} from "@shared/api/contracts";
import { AskModel } from "@shared/ui/AskModel";
import { Card } from "@shared/ui/Card";
import { Explain } from "@shared/ui/Explain";
import { StatTile } from "@shared/ui/StatTile";

import styles from "./EvaluationPage.module.css";

/**
 * The band standard BKT lands in on Junyi in the published literature.
 *
 * Shown as context for reading the measured figure, never as a target. A reproduction far
 * outside this band means the pipeline needs investigating; one inside it means the baseline
 * behaves as the literature says it does. Neither is a reason to adjust anything.
 */
const LITERATURE_NOTE =
  "Standard BKT is reported around 0.64 on Junyi and 0.73 to 0.76 on ASSISTments, with wide " +
  "variance by preprocessing. That band is here to read the figure against, not to hit.";

export function EvaluationPage() {
  const [results, setResults] = useState<EvaluationResults | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchEvaluationResults()
      .then((found) => {
        if (!cancelled) setResults(found);
      })
      .catch((cause: unknown) => {
        if (!cancelled) setError(cause instanceof Error ? cause.message : "Could not load results");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (error !== null) {
    return <p className={styles.error}>{error}</p>;
  }

  if (results === null) {
    return <p className={styles.loading}>Reading the result files…</p>;
  }

  return (
    <div className={styles.page}>
      <Card>
        <p className={styles.intro}>
          Every number on this page was produced by a script under <code>evaluation/</code> and
          read back from the artifact it wrote. Each result carries the commit, the seed and the
          dataset hashes of the run that produced it, so it can be reproduced or challenged.
          Nothing here is computed in the browser.
        </p>
      </Card>

      {results.predictiveAccuracy.map((run) => (
        <PredictiveAccuracySection key={run.provenance.artifact} run={run} />
      ))}

      {results.gapLocalisation.map((run) => (
        <GapLocalisationSection key={run.provenance.artifact} run={run} />
      ))}

      {results.notMeasured.map((study) => (
        <Card key={study.study} title={titleFor(study.study)} subtitle="Not yet measured">
          <p className={styles.notMeasured}>{study.reason}</p>
        </Card>
      ))}

      {results.unreadable.length === 0 ? null : (
        <Card title="Files this page could not read" subtitle="Named rather than skipped quietly">
          <ul className={styles.unreadable}>
            {results.unreadable.map((entry) => (
              <li key={entry.artifact}>
                <code>{entry.artifact}</code> — {entry.reason}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

const STUDY_TITLES: Readonly<Record<string, string>> = {
  predictive_accuracy: "Does the model predict answers correctly?",
  gap_localisation: "Does it find the concept the learner is actually missing?",
  usability: "Can a teacher use it?",
};

function titleFor(study: string): string {
  return STUDY_TITLES[study] ?? study;
}

function PredictiveAccuracySection({ run }: { readonly run: PredictiveAccuracyRun }) {
  const { metrics, preprocessing } = run;

  return (
    <Card
      title={titleFor("predictive_accuracy")}
      subtitle="Held-out prediction on Junyi Academy, one fit per knowledge component"
    >
      <div className={styles.section}>
        {run.partial ? (
          <p className={styles.partial}>
            This run stopped early. The figures below cover only the components it reached.
          </p>
        ) : null}

        <div className={styles.tiles}>
          <StatTile
            label="Accuracy of its predictions"
            value={metrics.weightedComponentAuc.toFixed(3)}
            note={`weighted by how much each concept was practised · ${metrics.componentsScored.toString()} concepts`}
          />
          <StatTile
            label="Typical concept"
            value={metrics.medianComponentAuc.toFixed(3)}
            note={`middle of ${metrics.componentsScored.toString()}; the average is ${metrics.meanComponentAuc.toFixed(3)}`}
          />
          <StatTile
            label="How far off each answer was"
            value={metrics.rmse.toFixed(3)}
            note="lower is closer; 0 would be perfect"
          />
          <StatTile
            label="Answers predicted"
            value={metrics.predictions.toLocaleString()}
            note={`${metrics.componentsSkipped.toString()} concepts skipped for too little data`}
          />
        </div>

        <p className={styles.reading}>
          <Explain term="auc">Accuracy here</Explain> is measured as AUC: the chance that a
          question the learner got right was given a higher predicted probability than one they
          got wrong. 0.50 is a coin flip. {LITERATURE_NOTE}
        </p>

        <div>
          <h3 className={styles.subheading}>How the concepts are spread</h3>
          <AucDistribution
            components={run.perComponent}
            headline={metrics.weightedComponentAuc}
          />
        </div>

        <div>
          <h3 className={styles.subheading}>Why two figures, and why they differ</h3>
          <p className={styles.reading}>
            Pooling every prediction into one ranking gives {metrics.pooledAuc.toFixed(3)}, higher
            than the {metrics.weightedComponentAuc.toFixed(3)} above. The difference is not an
            improvement. Pooling rewards a model for separating easy concepts from hard ones,
            which it can do without knowing anything about a particular learner. The
            per-concept figure asks the question the system actually needs answered — within
            this one concept, does the estimate track this learner — so it is the one quoted.
          </p>
        </div>

        <div>
          <h3 className={styles.subheading}>How the data was prepared</h3>
          <p className={styles.reading}>
            Knowledge tracing results move a long way with preprocessing, so the choices are
            recorded rather than described. Split by {preprocessing.splitUnit}, holding out{" "}
            {(preprocessing.heldoutFraction * 100).toFixed(0)}% — no learner appears in both
            halves, so nothing is scored on a sequence it was fitted on. A concept was fitted
            only with at least {preprocessing.minimumStudents} learners and sequences of at
            least {preprocessing.minimumSequence}, the practical floor for stable convergence in
            the pyBKT literature; {preprocessing.numFits} fits per concept, best kept. Of{" "}
            {preprocessing.componentsInLog} concepts in the log,{" "}
            {preprocessing.componentsFittable} cleared that floor and{" "}
            {preprocessing.componentsTargeted} were fitted.
          </p>
        </div>

        <AskModel
          topic="evaluation_metric"
          label="What does this result actually say?"
          facts={{
            study: "predictive accuracy on held-out Junyi data",
            "what this system implements":
              "standard Bayesian Knowledge Tracing, the published baseline itself",
            "weighted per-concept AUC, the figure quoted":
              metrics.weightedComponentAuc.toFixed(4),
            "median per-concept AUC": metrics.medianComponentAuc.toFixed(4),
            "pooled AUC": metrics.pooledAuc.toFixed(4),
            RMSE: metrics.rmse.toFixed(4),
            "number of concepts scored": String(metrics.componentsScored),
            "number of predictions made": String(metrics.predictions),
            "what 0.50 would mean": "a coin flip, carrying no information",
            "published band for this method on this dataset": "around 0.64",
            /* Stated rather than left to inference. A model given the figure and the band
               described this as outperforming the baseline, when the system is the baseline
               and landing near it is the intended result. */
            "how to read the published band":
              "a sanity check, not a competitor. Landing inside it means the baseline was reproduced, which is the goal; it is not an improvement over anything",
            "run reproducible from its commit": run.provenance.reproducible ? "yes" : "no",
          }}
        />

        <RunProvenanceBlock provenance={run.provenance} />
      </div>
    </Card>
  );
}

function GapLocalisationSection({ run }: { readonly run: GapLocalisationRun }) {
  const { configuration } = run;
  const reference =
    run.perThreshold.find((sweep) => sweep.threshold === configuration.referenceThreshold) ??
    run.perThreshold[0];
  const deepest = reference?.perBudget[reference.perBudget.length - 1];

  return (
    <Card
      title={titleFor("gap_localisation")}
      subtitle={`Simulated learners with one known missing prerequisite · ${configuration.probesPerComponent.toString()} probes per concept`}
    >
      <div className={styles.section}>
        <p className={styles.reading}>
          Each of the {configuration.learnersSimulated} simulated learners was given one
          deliberately missing prerequisite, then failed a concept downstream of it. The tracer
          walked back. It is scored exactly right only when it halts on that one concept —
          nearby is not counted as a hit.
        </p>

        {deepest === undefined ? null : (
          <div className={styles.tiles}>
            <StatTile
              label="Found exactly the right concept"
              value={`${(deepest.exactRate * 100).toFixed(1)}%`}
              note={`${deepest.exact.toString()} of ${deepest.trials.toString()} · could plausibly be ${(deepest.exactRateLow * 100).toFixed(1)}% to ${(deepest.exactRateHigh * 100).toFixed(1)}%`}
            />
            <StatTile
              label="Probes used per diagnosis"
              value={deepest.meanProbes.toFixed(1)}
              note={`on average, from a budget of ${deepest.budget.toString()}`}
            />
            <StatTile
              label="Concepts checked per walk"
              value={deepest.meanVisited.toFixed(1)}
              note={`out of ${configuration.componentsInGraph.toString()} in the graph`}
            />
            <StatTile
              label="Ran out of probes"
              value={`${deepest.trials === 0 ? "0" : ((deepest.budgetExhausted / deepest.trials) * 100).toFixed(0)}%`}
              note={`${deepest.budgetExhausted.toString()} of ${deepest.trials.toString()} walks hit the budget`}
            />
          </div>
        )}

        <div>
          <h3 className={styles.subheading}>Does giving it more probes help?</h3>
          <BudgetCurves
            sweeps={run.perThreshold}
            referenceThreshold={configuration.referenceThreshold}
          />
          <p className={styles.reading}>
            The shaded band is the range the true rate could plausibly sit in given how many
            learners were simulated. Where bands overlap, the difference between two points is
            not something this many trials can settle.
          </p>
        </div>

        {deepest === undefined ? null : (
          <div>
            <h3 className={styles.subheading}>When it was wrong, how was it wrong?</h3>
            <VerdictBreakdown point={deepest} />
          </div>
        )}

        <div>
          <h3 className={styles.subheading}>What this run was set to</h3>
          <p className={styles.reading}>
            {configuration.parametersFitted} concepts had their own fitted parameters and{" "}
            {configuration.parametersPooled} fell back to pooled ones. A learner was only
            simulated from a failed concept with at least{" "}
            {configuration.minimumEstimableAncestors} estimable ancestors, from{" "}
            {configuration.candidateFailedComponents} concepts that qualified. The graph held{" "}
            {configuration.componentsInGraph} concepts and {configuration.edgesInGraph}{" "}
            prerequisite links. Each simulated learner answered{" "}
            {configuration.responsesPerComponent} questions per concept.
          </p>
        </div>

        <RunProvenanceBlock provenance={run.provenance} />
      </div>
    </Card>
  );
}
