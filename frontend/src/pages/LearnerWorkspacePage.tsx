/**
 * One learner at a time, with several held open at once.
 *
 * A teacher works through a group, not a person: they open three learners, compare, come back.
 * A single-selection screen makes that a repeated search. Tabs make each learner a place you
 * can return to, and the open set survives a reload because losing it on a refresh is the whole
 * reason people keep spreadsheets instead.
 *
 * Inside a tab the layout answers three questions in order: who is this, how are they doing,
 * and what should happen next. The rail holds identity and never moves. The spotlight leads
 * with the summary and only then the detail, because this is scanned, not read.
 *
 * Every panel is backed by something recorded. There is no attendance, no behaviour, no grade
 * average, because none of those exist in the data — structure with nothing behind it would
 * imply the system tracks things it does not.
 */

import { useCallback, useEffect, useState } from "react";

import { JourneyTree } from "@features/learner-journey/JourneyTree";
import { MasteryTrend } from "@features/learner-spotlight/MasteryTrend";
import {
  ApiError,
  fetchJourney,
  fetchLearnerEvidence,
  fetchLearnerMarks,
  fetchRegisteredLearners,
} from "@shared/api/client";
import type {
  LearnerEvidence,
  LearnerJourney,
  RecordedMark,
  RegisteredLearner,
} from "@shared/api/contracts";
import { cx } from "@shared/lib/cx";
import { AskModel } from "@shared/ui/AskModel";
import { Card } from "@shared/ui/Card";
import { SearchList } from "@shared/ui/SearchList";
import { StatTile } from "@shared/ui/StatTile";

import styles from "./LearnerWorkspacePage.module.css";

const THRESHOLD = 0.95;
const OPEN_TABS_KEY = "kda.openLearners";

type Section = "spotlight" | "concepts" | "evidence" | "sessions" | "marks";

const SECTIONS: readonly { readonly id: Section; readonly label: string; readonly group: string }[] =
  [
    { id: "spotlight", label: "Spotlight", group: "Standing" },
    { id: "concepts", label: "Concept by concept", group: "Standing" },
    { id: "evidence", label: "Evidence on file", group: "Record" },
    { id: "marks", label: "Marks", group: "Record" },
    { id: "sessions", label: "Sessions", group: "Record" },
  ];

interface LearnerData {
  readonly journey: LearnerJourney;
  readonly evidence: LearnerEvidence;
  readonly marks: readonly RecordedMark[];
}

function readable(componentId: string): string {
  return componentId.replace(/_/g, " ");
}

/**
 * The mean estimate per session, as a short string.
 *
 * Computed here and handed over, rather than leaving the model to work it out from a list of
 * assessments. It explains figures; it does not produce them.
 */
function sessionMeans(journey: LearnerJourney): string {
  const assessments = journey.areas
    .flatMap((area) => area.topics)
    .flatMap((topic) => topic.components)
    .flatMap((component) => component.assessments);

  return (
    journey.sessions
      .map((session, index) => {
        const values = assessments
          .filter((assessment) => assessment.sessionId === session.sessionId)
          .map((assessment) => assessment.posterior);
        if (values.length === 0) return null;
        const mean = values.reduce((sum, value) => sum + value, 0) / values.length;
        return `session ${String(index + 1)} ${(mean * 100).toFixed(0)}%`;
      })
      .filter((entry): entry is string => entry !== null)
      .join(", ") || "none recorded"
  );
}

function when(iso: string | null): string {
  return iso === null
    ? "not yet"
    : new Date(iso).toLocaleDateString(undefined, { dateStyle: "medium" });
}

function readOpenTabs(): readonly string[] {
  try {
    const raw = window.localStorage.getItem(OPEN_TABS_KEY);
    if (raw === null) return [];
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string") : [];
  } catch {
    // A corrupt or unavailable store is not worth failing the screen over.
    return [];
  }
}

export function LearnerWorkspacePage() {
  const [learners, setLearners] = useState<readonly RegisteredLearner[]>([]);
  const [open, setOpen] = useState<readonly string[]>(readOpenTabs);
  const [current, setCurrent] = useState<string | null>(null);
  const [section, setSection] = useState<Section>("spotlight");
  const [data, setData] = useState<LearnerData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchRegisteredLearners()
      .then(setLearners)
      .catch((cause: unknown) => {
        setError(cause instanceof ApiError ? cause.message : "Could not reach the API.");
      });
  }, []);

  useEffect(() => {
    window.localStorage.setItem(OPEN_TABS_KEY, JSON.stringify(open));
    if (current === null && open.length > 0) setCurrent(open[0] ?? null);
    if (current !== null && !open.includes(current)) setCurrent(open[0] ?? null);
  }, [open, current]);

  const load = useCallback((code: string) => {
    setLoading(true);
    setError(null);
    Promise.all([fetchJourney(code), fetchLearnerEvidence(code), fetchLearnerMarks(code)])
      .then(([journey, evidence, marks]) => {
        setData({ journey, evidence, marks });
      })
      .catch((cause: unknown) => {
        setData(null);
        setError(cause instanceof ApiError ? cause.message : "Could not load this learner.");
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    if (current === null) {
      setData(null);
      return;
    }
    load(current);
  }, [current, load]);

  function openLearner(code: string) {
    setOpen((current_) => (current_.includes(code) ? current_ : [...current_, code]));
    setCurrent(code);
    setSection("spotlight");
  }

  function closeLearner(code: string) {
    setOpen((current_) => current_.filter((entry) => entry !== code));
  }

  const learner = learners.find((entry) => entry.code === current) ?? null;
  const unopened = learners.filter((entry) => !open.includes(entry.code));

  return (
    <div className={styles.workspace}>
      <div className={styles.tabBar} role="tablist" aria-label="Open learners">
        {open.map((code) => {
          const found = learners.find((entry) => entry.code === code);
          return (
            <div key={code} className={cx(styles.tab, code === current && styles.tabCurrent)}>
              <button
                type="button"
                role="tab"
                aria-selected={code === current}
                className={styles.tabButton}
                onClick={() => {
                  setCurrent(code);
                  setSection("spotlight");
                }}
              >
                <span className={styles.tabCode}>{code}</span>
                {found !== undefined ? (
                  <span className={styles.tabWhere}>
                    {found.yearGroup}
                    {found.classLabel !== "" ? ` ${found.classLabel}` : ""}
                  </span>
                ) : null}
              </button>
              <button
                type="button"
                className={styles.tabClose}
                aria-label={`Close ${code}`}
                onClick={() => {
                  closeLearner(code);
                }}
              >
                ✕
              </button>
            </div>
          );
        })}

        {unopened.length > 0 ? (
          <details className={styles.opener}>
            <summary className={styles.openerSummary}>+ Open a learner</summary>
            <div className={styles.openerPanel}>
              <SearchList
                label="Learner"
                options={unopened.map((entry) => ({
                  id: entry.code,
                  label: entry.code,
                  detail: `${entry.yearGroup}${entry.classLabel !== "" ? ` · ${entry.classLabel}` : ""}`,
                }))}
                selected={null}
                onSelect={openLearner}
                placeholder="Search learners…"
                emptyMessage="No learner matches that."
              />
            </div>
          </details>
        ) : null}
      </div>

      {current === null ? (
        <Card>
          <p className={styles.blank}>
            {learners.length === 0
              ? "No learner is registered yet. Add one first."
              : "Open a learner above."}
          </p>
        </Card>
      ) : (
        <div className={styles.body}>
          <aside className={styles.rail}>
            <div className={styles.identity}>
              <p className={styles.identityCode}>{current}</p>
              {learner !== null ? (
                <p className={styles.identityWhere}>
                  Year {learner.yearGroup}
                  {learner.classLabel !== "" ? ` · Class ${learner.classLabel}` : ""}
                </p>
              ) : null}
              <div className={styles.identityFacts}>
                <div>
                  <dt>Concepts banked</dt>
                  <dd>{data?.journey.bankedComponents ?? "—"}</dd>
                </div>
                <div>
                  <dt>Last seen</dt>
                  <dd>{data === null ? "—" : when(data.journey.lastSeen)}</dd>
                </div>
              </div>
              {learner !== null && learner.note !== "" ? (
                <p className={styles.identityNote}>{learner.note}</p>
              ) : null}
            </div>

            <nav className={styles.sections} aria-label="Sections">
              {["Standing", "Record"].map((group) => (
                <div key={group} className={styles.sectionGroup}>
                  <p className={styles.sectionHeading}>{group}</p>
                  {SECTIONS.filter((entry) => entry.group === group).map((entry) => (
                    <button
                      key={entry.id}
                      type="button"
                      className={cx(
                        styles.sectionLink,
                        section === entry.id && styles.sectionCurrent,
                      )}
                      aria-current={section === entry.id ? "true" : undefined}
                      onClick={() => {
                        setSection(entry.id);
                      }}
                    >
                      {entry.label}
                    </button>
                  ))}
                </div>
              ))}
            </nav>
          </aside>

          <main className={styles.main}>
            {error !== null ? (
              <p className={styles.error} role="alert">
                {error}
              </p>
            ) : null}

            {loading || data === null ? (
              <Card>
                <p className={styles.blank}>{loading ? "Loading…" : "Nothing to show yet."}</p>
              </Card>
            ) : section === "spotlight" ? (
              <Spotlight data={data} />
            ) : section === "concepts" ? (
              <ConceptStanding data={data} />
            ) : section === "evidence" ? (
              <EvidenceSection evidence={data.evidence} />
            ) : section === "marks" ? (
              <MarksSection marks={data.marks} />
            ) : (
              <SessionsSection data={data} />
            )}
          </main>
        </div>
      )}
    </div>
  );
}

function Spotlight({ data }: { readonly data: LearnerData }) {
  const { journey, evidence } = data;
  const needsEvidence = evidence.concepts.filter((entry) => entry.unseen === 0);

  return (
    <div className={styles.spotlight}>
      <div className={styles.tiles}>
        <StatTile
          label="Concepts learned"
          value={`${journey.componentsMastered.toString()} of ${journey.componentsAssessed.toString()}`}
          note="reached 95% and were banked"
          tone={journey.componentsMastered > 0 ? "good" : "neutral"}
        />
        <StatTile
          label="Answers on file"
          value={evidence.totalRecorded.toString()}
          note={`across ${evidence.concepts.length.toString()} concept${evidence.concepts.length === 1 ? "" : "s"}`}
        />
        <StatTile
          label="Still usable"
          value={evidence.totalUnseen.toString()}
          note={
            evidence.totalUnseen === 0
              ? "a diagnosis has nothing left to ask"
              : "not yet used by a diagnosis"
          }
          tone={evidence.totalUnseen === 0 ? "warning" : "neutral"}
        />
        <StatTile
          label="Sessions"
          value={journey.sessions.length.toString()}
          note={`first seen ${when(journey.firstSeen)}`}
        />
      </div>

      <div className={styles.split}>
        <div className={styles.splitMain}>
          <Card title="How their mastery has moved" subtitle="Each session, against the 95% line">
            <MasteryTrend journey={journey} threshold={THRESHOLD} />
            <AskModel
              topic="learner_trend"
              label="What does this movement show?"
              facts={{
                sessions: String(journey.sessions.length),
                "concepts assessed": String(journey.componentsAssessed),
                "concepts reaching 95%": String(journey.componentsMastered),
                "answers used in total": String(journey.totalProbes),
                "first session": when(journey.firstSeen),
                "most recent session": when(journey.lastSeen),
                "estimate per session": sessionMeans(journey),
              }}
            />
          </Card>
        </div>

        <div className={styles.splitSide}>
          <Card title="Most recent session">
            {journey.sessions.length === 0 ? (
              <p className={styles.blank}>No session recorded yet.</p>
            ) : (
              <LatestSession data={data} />
            )}
          </Card>

          <Card title="What needs attention">
            {needsEvidence.length === 0 && journey.componentsAssessed > 0 ? (
              <p className={styles.blank}>Every concept still has answers left to use.</p>
            ) : needsEvidence.length === 0 ? (
              <p className={styles.blank}>Nothing recorded yet.</p>
            ) : (
              <>
                <p className={styles.attentionLead}>
                  Every answer on file at these has been used. Record more before the next
                  diagnosis.
                </p>
                <ul className={styles.attentionList}>
                  {needsEvidence.map((entry) => (
                    <li key={entry.componentId}>
                      <span className={styles.conceptName}>{readable(entry.componentId)}</span>
                      <span className={styles.attentionCount}>
                        {entry.correct} of {entry.recorded} right, all used
                      </span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}

function LatestSession({ data }: { readonly data: LearnerData }) {
  const session = data.journey.sessions[data.journey.sessions.length - 1];
  if (session === undefined) return null;

  const assessed = data.journey.areas
    .flatMap((area) => area.topics)
    .flatMap((topic) => topic.components)
    .flatMap((component) =>
      component.assessments
        .filter((assessment) => assessment.sessionId === session.sessionId)
        .map((assessment) => ({ componentId: component.componentId, assessment })),
    );

  return (
    <>
      <dl className={styles.details}>
        <div>
          <dt>When</dt>
          <dd>{when(session.startedAt)}</dd>
        </div>
        <div>
          <dt>Concepts</dt>
          <dd>{session.components}</dd>
        </div>
        <div>
          <dt>Answers used</dt>
          <dd>{session.probesServed}</dd>
        </div>
        <div>
          <dt>Reached 95%</dt>
          <dd>{session.mastered}</dd>
        </div>
      </dl>

      {assessed.length === 0 ? null : (
        <ul className={styles.movement}>
          {assessed.map(({ componentId, assessment }) => (
            <li key={componentId}>
              <span className={styles.conceptName}>{readable(componentId)}</span>
              <span className={styles.move}>
                {(assessment.prior * 100).toFixed(0)}% → {(assessment.posterior * 100).toFixed(0)}%
              </span>
              <span className={cx(styles.pill, assessment.mastered ? styles.pillGood : styles.pillPlain)}>
                {assessment.mastered ? "learned" : "not yet"}
              </span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

/** Every concept the learner stands at, with what the verdict rests on. */
function ConceptStanding({ data }: { readonly data: LearnerData }) {
  const rows = data.journey.areas.flatMap((area) =>
    area.topics.flatMap((topic) =>
      topic.components.map((component) => {
        const latest = component.assessments[component.assessments.length - 1];
        const evidence = data.evidence.concepts.find(
          (entry) => entry.componentId === component.componentId,
        );
        return { area: area.area, topic: topic.topic, component, latest, evidence };
      }),
    ),
  );

  if (rows.length === 0) {
    return (
      <Card>
        <p className={styles.blank}>Nothing assessed yet.</p>
      </Card>
    );
  }

  return (
    <Card
      title="Concept by concept"
      subtitle="Where they stand, and what each verdict rests on"
    >
      <ul className={styles.standing}>
        {rows.map(({ area, topic, component, latest, evidence }) => (
          <li key={component.componentId} className={styles.standingRow}>
            <div className={styles.standingName}>
              <span className={styles.conceptName}>{readable(component.componentId)}</span>
              <span className={styles.standingWhere}>
                {area} · {topic}
              </span>
            </div>

            <div className={styles.standingBar} aria-hidden="true">
              <span
                className={styles.standingFill}
                style={{ width: `${((latest?.posterior ?? 0) * 100).toFixed(1)}%` }}
              />
              <span className={styles.standingLine} style={{ left: `${(THRESHOLD * 100).toFixed(0)}%` }} />
            </div>

            <span className={styles.standingValue}>
              {latest === undefined ? "—" : `${(latest.posterior * 100).toFixed(0)}%`}
            </span>

            <div className={styles.chips}>
              <span className={cx(styles.pill, component.mastered ? styles.pillGood : styles.pillPlain)}>
                {component.mastered ? "learned" : "not yet"}
              </span>
              {latest?.evidence === "pooled" ? (
                <span className={cx(styles.pill, styles.pillWarn)}>pooled parameters</span>
              ) : null}
              {evidence !== undefined && evidence.unseen === 0 ? (
                <span className={cx(styles.pill, styles.pillWarn)}>no answers left</span>
              ) : null}
              <span className={styles.pillMuted}>
                {component.totalProbes} answer{component.totalProbes === 1 ? "" : "s"} ·{" "}
                {component.sessions} session{component.sessions === 1 ? "" : "s"}
              </span>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function EvidenceSection({ evidence }: { readonly evidence: LearnerEvidence }) {
  if (evidence.concepts.length === 0) {
    return (
      <Card>
        <p className={styles.blank}>No answers recorded yet.</p>
      </Card>
    );
  }
  return (
    <Card title="Evidence on file" subtitle="Answers a diagnosis has used are not offered again">
      <ul className={styles.evidence}>
        {evidence.concepts.map((entry) => (
          <li key={entry.componentId}>
            <span className={styles.conceptName}>{readable(entry.componentId)}</span>
            <span className={styles.counts}>
              {entry.correct} of {entry.recorded} right
            </span>
            <span className={styles.counts}>{entry.consumed} used</span>
            <span className={cx(styles.counts, entry.unseen === 0 && styles.spent)}>
              {entry.unseen} left
            </span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function MarksSection({ marks }: { readonly marks: readonly RecordedMark[] }) {
  if (marks.length === 0) {
    return (
      <Card>
        <p className={styles.blank}>
          No marks recorded. Answers entered one at a time appear under Evidence.
        </p>
      </Card>
    );
  }
  return (
    <Card title="Marks" subtitle="As they were written, before being turned into answers">
      <ul className={styles.evidence}>
        {marks.map((mark) => (
          <li key={`${mark.componentId}-${mark.recordedAt}`}>
            <span className={styles.conceptName}>{readable(mark.componentId)}</span>
            <span className={styles.counts}>
              {mark.score} / {mark.outOf}
            </span>
            <span className={styles.counts}>{mark.percentage.toFixed(0)}%</span>
            <span className={styles.counts}>{when(mark.recordedAt)}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function SessionsSection({ data }: { readonly data: LearnerData }) {
  return (
    <div className={styles.spotlight}>
      <Card title="Sessions" subtitle="Each sitting, in the order it happened">
        {data.journey.sessions.length === 0 ? (
          <p className={styles.blank}>No sessions yet.</p>
        ) : (
          <ul className={styles.evidence}>
            {data.journey.sessions.map((session, index) => (
              <li key={session.sessionId}>
                <span className={styles.conceptName}>Session {index + 1}</span>
                <span className={styles.counts}>{when(session.startedAt)}</span>
                <span className={styles.counts}>{session.components} concepts</span>
                <span className={styles.counts}>{session.probesServed} answers</span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title="Full history" subtitle="Area, then topic, then concept, then every assessment">
        <JourneyTree areas={data.journey.areas} />
      </Card>
    </div>
  );
}
