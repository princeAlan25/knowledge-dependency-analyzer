/**
 * The teacher dashboard: pick a learner and a component they failed, see why.
 *
 * A page composes features and holds the state they share. No diagnostic logic lives here -
 * the walk happens on the server, and how a node is coloured is decided in entities/.
 */

import { useCallback, useEffect, useState } from "react";

import { buildStates, tracePath, type ComponentState } from "@entities/mastery-state/model";
import { DagExplorer } from "@features/dag-explorer/DagExplorer";
import { Legend } from "@features/dag-explorer/Legend";
import { GapReport } from "@features/gap-report/GapReport";
import { ApiError, createTrace, fetchGraph, fetchStudentMastery } from "@shared/api/client";
import type { PrerequisiteGraph, Trace } from "@shared/api/contracts";

import styles from "./DashboardPage.module.css";

export function DashboardPage() {
  const [graph, setGraph] = useState<PrerequisiteGraph | null>(null);
  const [studentId, setStudentId] = useState("131169");
  const [componentId, setComponentId] = useState("multiplying_fractions");
  const [trace, setTrace] = useState<Trace | null>(null);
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
      const banked = await fetchStudentMastery(studentId);
      const result = await createTrace(studentId, componentId);
      setTrace(result);
      setStates(buildStates(banked.assessed, result, result.threshold));
    } catch (cause: unknown) {
      setTrace(null);
      setStates(new Map());
      setError(cause instanceof ApiError ? cause.message : "The trace could not be run.");
    } finally {
      setBusy(false);
    }
  }, [studentId, componentId]);

  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <h1 className={styles.title}>Knowledge Dependency Analyzer</h1>
        <p className={styles.subtitle}>
          Where a learner&rsquo;s failure actually begins.
          {graph
            ? ` ${String(graph.statistics.components)} components, ${String(graph.statistics.edges)} prerequisite edges, longest chain ${String(graph.statistics.maxDepth)}.`
            : ""}
        </p>
      </header>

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
        <button type="submit" disabled={busy || graph === null}>
          {busy ? "Tracing…" : "Trace"}
        </button>
      </form>

      {error !== null ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      {trace !== null && graph !== null ? (
        <div className={styles.results}>
          <GapReport trace={trace} />
          <section aria-label="Prerequisite graph">
            <DagExplorer
              failedComponentId={trace.failedComponentId}
              edges={graph.edges}
              states={states}
              onPath={tracePath(trace)}
              gapComponentId={trace.gapComponentId}
            />
            <Legend />
          </section>
        </div>
      ) : null}

      {trace === null && error === null ? (
        <p className={styles.hint}>
          Enter a learner and a component they failed, then trace. The graph drawn is the
          ancestry of that component — everything the walk could have considered.
        </p>
      ) : null}
    </main>
  );
}
