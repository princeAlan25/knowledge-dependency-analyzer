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
import { CurriculumStatus } from "@features/curriculum-status/CurriculumStatus";
import { DagExplorer } from "@features/dag-explorer/DagExplorer";
import { Legend } from "@features/dag-explorer/Legend";
import { GapReport } from "@features/gap-report/GapReport";
import { PosteriorChart } from "@features/trace-chart/PosteriorChart";
import {
  ApiError,
  createTrace,
  fetchGraph,
  fetchLearners,
  fetchStudentMastery,
} from "@shared/api/client";
import type {
  LearnerSummary,
  MasteryState,
  PrerequisiteGraph,
  Trace,
} from "@shared/api/contracts";
import { Badge } from "@shared/ui/Badge";
import { Card } from "@shared/ui/Card";
import { Explain, Guidance } from "@shared/ui/Explain";
import { SearchList } from "@shared/ui/SearchList";
import { StatTile } from "@shared/ui/StatTile";

import styles from "./DashboardPage.module.css";

export function DashboardPage() {
  const [graph, setGraph] = useState<PrerequisiteGraph | null>(null);
  const [learners, setLearners] = useState<readonly LearnerSummary[]>([]);
  const [studentId, setStudentId] = useState("");
  const [componentId, setComponentId] = useState("");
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
            ? `Could not load the concept graph: ${cause.message}`
            : "Could not reach the API. Is the backend running?",
        );
      });

    // A failure here is not fatal: a user who knows an identifier can still work without the
    // list, so it does not replace the page with an error.
    fetchLearners()
      .then((found) => {
        setLearners(found);
        if (found.length > 0 && found[0] !== undefined) setStudentId(found[0].studentId);
      })
      .catch(() => {
        setLearners([]);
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
      <Guidance>
        Pick a learner and the concept they got stuck on. The system walks backwards through
        everything that concept depends on and stops at the{" "}
        <Explain term="gap">earliest thing they have not learned yet</Explain> — the point
        where teaching will actually help. Nothing here is guessed: every verdict shows what it
        was based on.
      </Guidance>

      <Card title="Choose a learner and a concept" padded>
        <div className={styles.pickers}>
          <SearchList
            label="Learner"
            options={learners.map((learner) => ({
              id: learner.studentId,
              label: learner.studentId,
              detail:
                learner.componentsAssessed === 0
                  ? "not assessed yet"
                  : `${learner.componentsMastered.toString()} of ${learner.componentsAssessed.toString()} concepts mastered`,
              badge:
                learner.sessions === 0
                  ? undefined
                  : `${learner.sessions.toString()} session${learner.sessions === 1 ? "" : "s"}`,
            }))}
            selected={studentId}
            onSelect={setStudentId}
            placeholder="Search learners…"
            emptyMessage="No learner matches that. Learners appear here once they have been assessed."
          />

          <SearchList
            label="Concept the learner got stuck on"
            options={(graph?.componentIds ?? []).map((id) => ({
              id,
              label: id,
              detail: id.replace(/_/g, " "),
            }))}
            selected={componentId}
            onSelect={setComponentId}
            placeholder="Search concepts…"
            emptyMessage="No concept matches that."
          />
        </div>

        <div className={styles.runRow}>
          <p className={styles.chosen}>
            {studentId === "" || componentId === "" ? (
              "Choose one of each to continue."
            ) : (
              <>
                Diagnosing <code>{studentId}</code> on <code>{componentId}</code>
              </>
            )}
          </p>
          <button
            type="button"
            className={styles.run}
            onClick={() => {
              void runTrace();
            }}
            disabled={busy || graph === null || studentId === "" || componentId === ""}
          >
            {busy ? "Working…" : "Find the gap"}
          </button>
        </div>
      </Card>

      {error !== null ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      <div className={styles.tiles}>
        <StatTile
          label="Concepts in the syllabus"
          value={graph === null ? "—" : graph.statistics.components.toLocaleString()}
          note={
            graph === null
              ? "loading"
              : `${graph.statistics.edges.toLocaleString()} "must learn first" links`
          }
          title="Every concept ingested from the dataset, and the prerequisite links between them"
        />
        <StatTile
          label="Longest learning chain"
          value={graph === null ? "—" : String(graph.statistics.maxDepth)}
          note={graph === null ? "loading" : "concepts deep, start to finish"}
          title="The longest run of concepts that must be learned in order"
        />
        <StatTile
          label="Concepts checked"
          value={trace === null ? "—" : String(trace.visited)}
          note={trace === null ? "run a diagnosis to fill this in" : "in this diagnosis"}
          title="How many concepts the system had to look at before it found the gap"
        />
        <StatTile
          label="Answers it could not trust"
          value={trace === null ? "—" : String(weak)}
          tone={weak > 0 ? "warning" : "neutral"}
          note={
            trace === null
              ? "run a diagnosis to fill this in"
              : weak === 0
                ? "every verdict is well supported"
                : `of ${String(trace.visited)} concepts checked`
          }
          title="Concepts where a correct answer barely distinguishes knowing from guessing, so the verdict cannot be relied on"
        />
      </div>

      {trace !== null && graph !== null ? (
        <>
          <div className={styles.stack}>
            <Card
              title="What to teach next"
              subtitle={`Learner ${trace.studentId} · ${trace.failedComponentId.replace(/_/g, " ")}`}
            >
              <GapReport trace={trace} />
            </Card>

            <Card
              title="How confident the system was at each step"
              subtitle="Left to right is the order it checked them. Anything above the dotted line counts as learned."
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
                      <th scope="col">Concept</th>
                      <th scope="col">
                        <Explain term="posterior">Confidence</Explain>
                      </th>
                      <th scope="col">
                        <Explain term="probe">Questions</Explain>
                      </th>
                      <th scope="col">Based on</th>
                      <th scope="col">Verdict</th>
                    </tr>
                  </thead>
                  <tbody>
                    {banked.map((entry) => (
                      <tr key={entry.componentId}>
                        <th scope="row">
                          <code>{entry.componentId}</code>
                        </th>
                        <td className="tabular">{(entry.posterior * 100).toFixed(0)}%</td>
                        <td className="tabular">{entry.probesServed}</td>
                        <td>
                          <Explain term={entry.evidence === "pooled" ? "pooled" : "fitted"}>
                            {entry.evidence === "pooled" ? "average data" : "its own data"}
                          </Explain>
                        </td>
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
            Choose a learner and the concept they got stuck on, then press{" "}
            <strong>Find the gap</strong>. The system works backwards through everything that
            concept depends on and stops at the first thing the learner has not learned yet but
            is ready to learn.
          </p>
        </Card>
      )}

      <CurriculumStatus subDomain="linear_equations" />
    </>
  );
}
