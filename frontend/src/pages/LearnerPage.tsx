/**
 * One learner's profile and the whole of their recorded history.
 *
 * Everything here is observed. There are no schools, classes, assignments or examinations,
 * because none of those exist in the data — putting empty structure on screen would imply the
 * system tracks things it does not.
 */

import { useCallback, useEffect, useState } from "react";

import { JourneyTree } from "@features/learner-journey/JourneyTree";
import { ApiError, fetchJourney, fetchLearners } from "@shared/api/client";
import type { LearnerJourney, LearnerSummary } from "@shared/api/contracts";
import { Card } from "@shared/ui/Card";
import { Guidance } from "@shared/ui/Explain";
import { SearchList } from "@shared/ui/SearchList";
import { StatTile } from "@shared/ui/StatTile";

import styles from "./LearnerPage.module.css";

function when(iso: string | null): string {
  return iso === null ? "—" : new Date(iso).toLocaleDateString(undefined, { dateStyle: "medium" });
}

export function LearnerPage() {
  const [learners, setLearners] = useState<readonly LearnerSummary[]>([]);
  const [studentId, setStudentId] = useState("");
  const [journey, setJourney] = useState<LearnerJourney | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback((id: string) => {
    setBusy(true);
    setError(null);
    fetchJourney(id)
      .then((result) => {
        setJourney(result);
      })
      .catch((cause: unknown) => {
        setJourney(null);
        setError(
          cause instanceof ApiError
            ? cause.message
            : "Could not reach the API. Is the backend running?",
        );
      })
      .finally(() => {
        setBusy(false);
      });
  }, []);

  useEffect(() => {
    fetchLearners()
      .then((found) => {
        setLearners(found);
        if (found.length > 0 && found[0] !== undefined) setStudentId(found[0].studentId);
      })
      .catch((cause: unknown) => {
        setError(
          cause instanceof ApiError
            ? cause.message
            : "Could not reach the API. Is the backend running?",
        );
      });
  }, []);

  useEffect(() => {
    if (studentId !== "") load(studentId);
  }, [load, studentId]);

  const withoutHistory =
    journey === null ? 0 : Math.max(0, journey.bankedComponents - journey.componentsAssessed);

  return (
    <>
      <Guidance>
        Everything the system has observed about one learner, newest information last. Concepts
        are grouped the way the syllabus groups them, and each one can be opened to see every
        time the learner was asked about it and how their standing changed.
      </Guidance>

      <div className={styles.layout}>
        <Card title="Learners" subtitle={`${learners.length.toString()} on record`}>
          <SearchList
            label="Choose a learner"
            options={learners.map((learner) => ({
              id: learner.studentId,
              label: learner.studentId,
              detail:
                learner.componentsAssessed === 0
                  ? "not assessed yet"
                  : `${learner.componentsMastered.toString()} of ${learner.componentsAssessed.toString()} mastered`,
              badge:
                learner.sessions === 0
                  ? undefined
                  : `${learner.sessions.toString()} session${learner.sessions === 1 ? "" : "s"}`,
            }))}
            selected={studentId}
            onSelect={setStudentId}
            placeholder="Search learners…"
            emptyMessage="No learner matches that."
          />
        </Card>

        <div className={styles.detail}>
          {error !== null ? (
            <p className={styles.error} role="alert">
              {error}
            </p>
          ) : null}

          {busy && journey === null ? <p className={styles.loading}>Loading…</p> : null}

          {journey !== null ? (
            <>
              <div className={styles.tiles}>
                <StatTile
                  label="Concepts checked"
                  value={journey.componentsAssessed.toLocaleString()}
                  note="that this learner has been asked about"
                />
                <StatTile
                  label="Concepts mastered"
                  value={journey.componentsMastered.toLocaleString()}
                  tone={journey.componentsMastered > 0 ? "good" : "neutral"}
                  note={
                    journey.componentsAssessed === 0
                      ? "nothing checked yet"
                      : `of ${journey.componentsAssessed.toString()} checked`
                  }
                />
                <StatTile
                  label="Sittings"
                  value={journey.sessions.length.toLocaleString()}
                  note={`${journey.totalProbes.toString()} question${journey.totalProbes === 1 ? "" : "s"} answered`}
                  title="Each time this learner sat down and was asked about one or more concepts"
                />
                <StatTile
                  label="First seen"
                  value={when(journey.firstSeen)}
                  note={
                    journey.lastSeen === null ? "never assessed" : `last ${when(journey.lastSeen)}`
                  }
                />
              </div>

              {withoutHistory > 0 ? (
                <p className={styles.notice}>
                  {withoutHistory} concept{withoutHistory === 1 ? " was" : "s were"} checked
                  before this system started keeping a history, so {withoutHistory === 1 ? "it shows" : "they show"}{" "}
                  a current standing with no sittings behind it. Nothing has been invented to
                  fill the gap.
                </p>
              ) : null}

              <Card
                title="Learning journey"
                subtitle="Grouped as the syllabus groups them. Open a concept to see every time it was checked."
              >
                <JourneyTree areas={journey.areas} />
              </Card>

              <Card title="Sittings" subtitle="Oldest first" padded={false}>
                {journey.sessions.length === 0 ? (
                  <p className={styles.emptySessions}>
                    No sittings recorded yet. One appears here each time this learner is
                    diagnosed.
                  </p>
                ) : (
                  <div className={styles.tableWrap}>
                    <table className={styles.table}>
                      <thead>
                        <tr>
                          <th scope="col">When</th>
                          <th scope="col">Concepts checked</th>
                          <th scope="col">Questions asked</th>
                          <th scope="col">Mastered</th>
                        </tr>
                      </thead>
                      <tbody>
                        {journey.sessions.map((session) => (
                          <tr key={session.sessionId}>
                            <th scope="row" className={styles.stamp}>
                              {new Date(session.startedAt).toLocaleString(undefined, {
                                dateStyle: "medium",
                                timeStyle: "short",
                              })}
                            </th>
                            <td className="tabular">{session.components}</td>
                            <td className="tabular">{session.probesServed}</td>
                            <td className="tabular">{session.mastered}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>
            </>
          ) : null}
        </div>
      </div>
    </>
  );
}
