/**
 * One learner's profile and the whole of their recorded history.
 *
 * Everything here is observed. There are no schools, classes, assignments or examinations,
 * because none of those exist in the data — putting empty structure on screen would imply the
 * system tracks things it does not.
 */

import { useCallback, useEffect, useState } from "react";

import { JourneyTree } from "@features/learner-journey/JourneyTree";
import { ApiError, fetchJourney } from "@shared/api/client";
import type { LearnerJourney } from "@shared/api/contracts";
import { Card } from "@shared/ui/Card";
import { StatTile } from "@shared/ui/StatTile";

import styles from "./LearnerPage.module.css";

function when(iso: string | null): string {
  return iso === null ? "—" : new Date(iso).toLocaleDateString(undefined, { dateStyle: "medium" });
}

export function LearnerPage() {
  const [studentId, setStudentId] = useState("131169");
  const [pending, setPending] = useState("131169");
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
    load(studentId);
  }, [load, studentId]);

  const withoutHistory =
    journey === null ? 0 : Math.max(0, journey.bankedComponents - journey.componentsAssessed);

  return (
    <>
      <form
        className={styles.controls}
        onSubmit={(event) => {
          event.preventDefault();
          setStudentId(pending);
        }}
      >
        <label className={styles.field}>
          <span>Learner</span>
          <input
            value={pending}
            onChange={(event) => {
              setPending(event.target.value);
            }}
            required
          />
        </label>
        <button type="submit" className={styles.run} disabled={busy}>
          {busy ? "Loading…" : "Open profile"}
        </button>
      </form>

      {error !== null ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      {journey !== null ? (
        <>
          <div className={styles.tiles}>
            <StatTile
              label="Components assessed"
              value={journey.componentsAssessed.toLocaleString()}
              note="with recorded history"
            />
            <StatTile
              label="Components mastered"
              value={journey.componentsMastered.toLocaleString()}
              tone={journey.componentsMastered > 0 ? "good" : "neutral"}
              note={
                journey.componentsAssessed === 0
                  ? "nothing assessed yet"
                  : `of ${journey.componentsAssessed.toString()} assessed`
              }
            />
            <StatTile
              label="Diagnostic sessions"
              value={journey.sessions.length.toLocaleString()}
              note={`${journey.totalProbes.toString()} probes answered`}
            />
            <StatTile
              label="First seen"
              value={when(journey.firstSeen)}
              note={journey.lastSeen === null ? "never assessed" : `last ${when(journey.lastSeen)}`}
            />
          </div>

          {withoutHistory > 0 ? (
            <p className={styles.notice}>
              {withoutHistory} component{withoutHistory === 1 ? " has" : "s have"} a concept bank
              entry but no recorded history. Assessment history is kept from the point the log
              was introduced, so anything assessed before that shows its standing without the
              sessions behind it. Nothing has been invented to fill the gap.
            </p>
          ) : null}

          <div className={styles.split}>
            <Card
              title="Journey"
              subtitle="Area, topic, component, and every observation in the order it happened"
            >
              <JourneyTree areas={journey.areas} />
            </Card>

            <Card title="Sessions" subtitle="Oldest first" padded={false}>
              {journey.sessions.length === 0 ? (
                <p className={styles.emptySessions}>No sessions recorded yet.</p>
              ) : (
                <div className={styles.tableWrap}>
                  <table className={styles.table}>
                    <thead>
                      <tr>
                        <th scope="col">When</th>
                        <th scope="col">Components</th>
                        <th scope="col">Probes</th>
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
          </div>
        </>
      ) : null}
    </>
  );
}
