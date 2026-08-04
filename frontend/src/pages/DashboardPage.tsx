/**
 * The teacher dashboard: pick a learner and a component they failed, see why.
 *
 * A page composes features and holds the state they share. No diagnostic logic lives here —
 * the walk happens on the server, and how a node is coloured is decided in entities/.
 *
 * Every figure on this page comes from the API. Where there is nothing to show, the tile says
 * so rather than displaying a zero: a dashboard that invents a number to look complete is
 * worse than one that admits it has not been asked a question yet.
 */

import { useCallback, useEffect, useState } from "react";

import { buildStates, tracePath, type ComponentState } from "@entities/mastery-state/model";
import { DagExplorer } from "@features/dag-explorer/DagExplorer";
import { Legend } from "@features/dag-explorer/Legend";
import { GapReport } from "@features/gap-report/GapReport";
import { PosteriorChart } from "@features/trace-chart/PosteriorChart";
import { ApiError, createTrace, fetchGraph, fetchStudentMastery } from "@shared/api/client";
import type { MasteryState, PrerequisiteGraph, Trace } from "@shared/api/contracts";
import { Badge } from "@shared/ui/Badge";
import { Card } from "@shared/ui/Card";
import { StatTile } from "@shared/ui/StatTile";

import styles from "./DashboardPage.module.css";

export function DashboardPage() {
  const [graph, setGraph] = useState<PrerequisiteGraph | null>(null);
  const [studentId, setStudentId] = useState("131169");
  const [componentId, setComponentId] = useState("multiplying_fractions");
  const [trace, setTrace] = useState<Trace | null>(null);
  const [banked, setBanked] = useState<readonly MasteryState[]>([]);
  const [states, setStates] = useState<ReadonlyMap<string, ComponentState>>(new Map());
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetchGraph()
      .then(setGraph)
      .catch((cause: unknown) => {
        setError(
          cause instanceof ApiError
            ? `Could not load the graph: ${cause.message}`
            : "Could not reach the API. Is the backend running?",
        );
      });
  }, []);

  const runTrace = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      // The bank first, so a component the trace never reaches still shows what an earlier
      // session established rather than going blank.
      const mastery = await fetchStudentMastery(studentId);
      const result = await createTrace(studentId, componentId);
      setBanked(mastery.assessed);
      setTrace(result);
      setStates(buildStates(mastery.assessed, result, result.threshold));
    } catch (cause: unknown) {
      setTrace(null);
      setBanked([]);
      setStates(new Map());
      setError(cause instanceof ApiError ? cause.message : "The trace could not be run.");
    } finally {
      setBusy(false);
    }
  }, [studentId, componentId]);

  const weak = trace?.weakVerdicts ?? 0;

  return (
    <>
      <form
        className={styles.controls}
        onSubmit={(event) => {
          event.preventDefault();
          void runTrace();
        }}
      >
        <label className={styles.field}>
          <span>Learner</span>
          <input
            value={studentId}
            onChange={(event) => {
              setStudentId(event.target.value);
            }}
            required
          />
        </label>
        <label className={styles.field}>
          <span>Failed component</span>
          <input
            value={componentId}
            onChange={(event) => {
              setComponentId(event.target.value);
            }}
            list="components"
            required
          />
        </label>
        <datalist id="components">
          {(graph?.componentIds ?? []).slice(0, 1000).map((id) => (
            <option key={id} value={id} />
          ))}
        </datalist>
        <button type="submit" className={styles.run} disabled={busy || graph === null}>
          {busy ? "Tracing…" : "Run diagnosis"}
        </button>
      </form>

      {error !== null ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      <div className={styles.tiles}>
        <StatTile
          label="Components in graph"
          value={graph === null ? "—" : graph.statistics.components.toLocaleString()}
          note={graph === null ? "loading" : `${String(graph.statistics.edges)} prerequisite edges`}
        />
        <StatTile
          label="Longest prerequisite chain"
          value={graph === null ? "—" : String(graph.statistics.maxDepth)}
          note={graph === null ? "loading" : `${String(graph.statistics.roots)} roots`}
        />
        <StatTile
          label="Components visited"
          value={trace === null ? "—" : String(trace.visited)}
          note={trace === null ? "no diagnosis run yet" : "in this walk"}
        />
        <StatTile
          label="Verdicts on weak evidence"
          value={trace === null ? "—" : String(weak)}
          tone={weak > 0 ? "warning" : "neutral"}
          note={
            trace === null
              ? "no diagnosis run yet"
              : weak === 0
                ? "all verdicts supported"
                : `of ${String(trace.visited)} visited`
          }
          title="Components whose fitted guess and slip rates leave them barely able to tell mastery from guessing"
        />
      </div>

      {trace !== null && graph !== null ? (
        <>
          <div className={styles.split}>
            <Card title="Diagnosis" subtitle={`Learner ${trace.studentId}`}>
              <GapReport trace={trace} />
            </Card>

            <Card
              title="Mastery along the walk"
              subtitle="Each visited component, in the order the walk reached it"
              action={
                trace.gapIsWeak ? (
                  <Badge tone="warning">gap rests on weak evidence</Badge>
                ) : trace.gapComponentId === null ? (
                  <Badge tone="good">nothing missing</Badge>
                ) : (
                  <Badge tone="accent">gap identified</Badge>
                )
              }
            >
              <PosteriorChart
                steps={trace.steps}
                threshold={trace.threshold}
                gapComponentId={trace.gapComponentId}
              />
            </Card>
          </div>

          <Card
            title="Prerequisite graph behind this failure"
            subtitle="The ancestry of the failed component — everything the walk could have considered"
          >
            <DagExplorer
              failedComponentId={trace.failedComponentId}
              edges={graph.edges}
              states={states}
              onPath={tracePath(trace)}
              gapComponentId={trace.gapComponentId}
            />
            <Legend />
          </Card>

          {banked.length > 0 ? (
            <Card
              title="Concept bank"
              subtitle={`${String(banked.length)} component(s) this learner has been assessed at`}
              padded={false}
            >
              <div className={styles.tableWrap}>
                <table className={styles.table}>
                  <thead>
                    <tr>
                      <th scope="col">Component</th>
                      <th scope="col">Posterior</th>
                      <th scope="col">Probes</th>
                      <th scope="col">Evidence</th>
                      <th scope="col">Verdict</th>
                    </tr>
                  </thead>
                  <tbody>
                    {banked.map((entry) => (
                      <tr key={entry.componentId}>
                        <th scope="row">
                          <code>{entry.componentId}</code>
                        </th>
                        <td className="tabular">{entry.posterior.toFixed(4)}</td>
                        <td className="tabular">{entry.probesServed}</td>
                        <td>{entry.evidence}</td>
                        <td>
                          <Badge tone={entry.mastered ? "good" : "critical"}>
                            {entry.mastered ? "mastered" : "not mastered"}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          ) : null}
        </>
      ) : (
        <Card title="No diagnosis yet">
          <p className={styles.hint}>
            Enter a learner and a component they failed, then run the diagnosis. The walk goes
            backwards through that component&rsquo;s prerequisites and stops at the earliest
            one the learner has not mastered but is equipped to learn.
          </p>
        </Card>
      )}
    </>
  );
}
