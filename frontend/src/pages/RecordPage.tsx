/**
 * Where the evidence goes in.
 *
 * Everything else in this system is derived — posteriors, the backward walk, the Concept Bank,
 * the journey, every figure on the evaluation screen. All of it is computed from one thing:
 * whether a learner got a question right or wrong. This is the only screen that supplies it.
 *
 * Three design decisions carry the screen.
 *
 * It is a numbered flow rather than a page of forms, because the steps are genuinely ordered —
 * you cannot record answers for nobody, and you cannot diagnose from nothing. The numbers
 * encode that dependency; they are not decoration.
 *
 * Answers are entered with the keyboard as well as the mouse. A teacher marking twenty answers
 * off a worksheet should not have to aim at a button twenty times, so R and W work, and the
 * sequence strip below shows what has landed.
 *
 * A mark's ambiguity is drawn, not described. `MarkRangeGauge` puts the range on a track
 * against the threshold, so a band straddling the line reads instantly as "this cannot decide".
 */

import { useCallback, useEffect, useMemo, useState } from "react";

import { MarkRangeGauge } from "@features/mark-gauge/MarkRangeGauge";
import {
  diagnoseLearner,
  fetchGraph,
  fetchLearnerEvidence,
  fetchRegisteredLearners,
  recordAttempts,
  recordMarks,
} from "@shared/api/client";
import type {
  Diagnosis,
  LearnerEvidence,
  MarkBounds,
  RegisteredLearner,
} from "@shared/api/contracts";
import { cx } from "@shared/lib/cx";
import { AskModel } from "@shared/ui/AskModel";
import { Card } from "@shared/ui/Card";
import { SearchList } from "@shared/ui/SearchList";
import { StatTile } from "@shared/ui/StatTile";

import styles from "./RecordPage.module.css";

const THRESHOLD = 0.95;

interface Draft {
  readonly componentId: string;
  readonly outcomes: readonly boolean[];
}

function readable(componentId: string): string {
  return componentId.replace(/_/g, " ");
}

function Step({
  number,
  title,
  hint,
  children,
  muted = false,
}: {
  readonly number: number;
  readonly title: string;
  readonly hint?: string;
  readonly children: React.ReactNode;
  readonly muted?: boolean;
}) {
  return (
    <section className={cx(styles.step, muted && styles.stepMuted)}>
      <header className={styles.stepHead}>
        <span className={styles.stepNumber} aria-hidden="true">
          {number}
        </span>
        <div>
          <h2 className={styles.stepTitle}>{title}</h2>
          {hint !== undefined ? <p className={styles.stepHint}>{hint}</p> : null}
        </div>
      </header>
      <div className={styles.stepBody}>{children}</div>
    </section>
  );
}

export function RecordPage() {
  const [learners, setLearners] = useState<readonly RegisteredLearner[]>([]);
  const [componentIds, setComponentIds] = useState<readonly string[]>([]);
  const [code, setCode] = useState<string | null>(null);
  const [evidence, setEvidence] = useState<LearnerEvidence | null>(null);
  const [mode, setMode] = useState<"answers" | "marks">("answers");
  const [diagnosis, setDiagnosis] = useState<Diagnosis | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([fetchRegisteredLearners(), fetchGraph()])
      .then(([found, graph]) => {
        setLearners(found);
        setComponentIds(graph.componentIds);
      })
      .catch((cause: unknown) => {
        setError(cause instanceof Error ? cause.message : "Could not load");
      });
  }, []);

  const refreshEvidence = useCallback(async () => {
    if (code === null) return;
    setEvidence(await fetchLearnerEvidence(code));
  }, [code]);

  useEffect(() => {
    if (code === null) return;
    setDiagnosis(null);
    void fetchLearnerEvidence(code)
      .then(setEvidence)
      .catch(() => {
        setEvidence(null);
      });
  }, [code]);

  const learner = learners.find((entry) => entry.code === code) ?? null;

  return (
    <div className={styles.page}>
      {learner !== null ? (
        <div className={styles.contextBar}>
          <span className={styles.contextLabel}>Recording for</span>
          <span className={styles.contextCode}>{learner.code}</span>
          <span className={styles.contextWhere}>
            {learner.yearGroup}
            {learner.classLabel !== "" ? ` · ${learner.classLabel}` : ""}
          </span>
          {evidence !== null ? (
            <span className={styles.contextEvidence}>
              {evidence.totalRecorded} answer{evidence.totalRecorded === 1 ? "" : "s"} on file
            </span>
          ) : null}
          <button
            type="button"
            className={styles.contextChange}
            onClick={() => {
              setCode(null);
            }}
          >
            Change
          </button>
        </div>
      ) : null}

      <Step number={1} title="Whose answers are these?" hint="Registered learners only">
        {learners.length === 0 ? (
          <p className={styles.empty}>
            No learner is registered yet. Add one on the <strong>Add a learner</strong> screen
            first.
          </p>
        ) : (
          <SearchList
            label="Learner"
            options={learners.map((entry) => ({
              id: entry.code,
              label: entry.code,
              detail: `${entry.yearGroup}${entry.classLabel !== "" ? ` · ${entry.classLabel}` : ""}`,
            }))}
            selected={code}
            onSelect={setCode}
            placeholder="Search learners…"
            emptyMessage="No learner matches that."
          />
        )}
      </Step>

      <Step
        number={2}
        title="What did they do?"
        hint="Answer by answer is more accurate; a mark is quicker"
        muted={code === null}
      >
        {code === null ? (
          <p className={styles.waiting}>Choose a learner above first.</p>
        ) : (
          <>
            <div className={styles.segmented} role="tablist" aria-label="How to record">
              <button
                type="button"
                role="tab"
                aria-selected={mode === "answers"}
                className={cx(styles.segment, mode === "answers" && styles.segmentOn)}
                onClick={() => {
                  setMode("answers");
                }}
              >
                Answer by answer
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "marks"}
                className={cx(styles.segment, mode === "marks" && styles.segmentOn)}
                onClick={() => {
                  setMode("marks");
                }}
              >
                Enter a mark
              </button>
            </div>

            {mode === "answers" ? (
              <AnswerEntry
                code={code}
                componentIds={componentIds}
                onSaved={refreshEvidence}
              />
            ) : (
              <MarksEntry code={code} componentIds={componentIds} onSaved={refreshEvidence} />
            )}
          </>
        )}
      </Step>

      {evidence !== null && evidence.concepts.length > 0 ? (
        <EvidencePanel evidence={evidence} />
      ) : null}

      <Step
        number={3}
        title="What should they be taught?"
        hint="Walks back from what they failed"
        muted={code === null}
      >
        {code === null ? (
          <p className={styles.waiting}>Choose a learner above first.</p>
        ) : (
          <DiagnoseControl
            code={code}
            componentIds={componentIds}
            onDiagnosed={(result) => {
              setDiagnosis(result);
              void refreshEvidence();
            }}
          />
        )}
      </Step>

      {diagnosis === null ? null : <DiagnosisResult diagnosis={diagnosis} />}

      {error !== null ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

/** Answer-by-answer entry. Keyboard first, because twenty answers is twenty aimed clicks. */
function AnswerEntry({
  code,
  componentIds,
  onSaved,
}: {
  readonly code: string;
  readonly componentIds: readonly string[];
  readonly onSaved: () => Promise<void>;
}) {
  const [drafts, setDrafts] = useState<readonly Draft[]>([]);
  const [picking, setPicking] = useState(false);
  const [active, setActive] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const total = useMemo(
    () => drafts.reduce((sum, draft) => sum + draft.outcomes.length, 0),
    [drafts],
  );

  const addOutcome = useCallback((componentId: string, correct: boolean) => {
    setDrafts((current) =>
      current.map((draft) =>
        draft.componentId === componentId
          ? { ...draft, outcomes: [...draft.outcomes, correct] }
          : draft,
      ),
    );
  }, []);

  // R and W mark the concept last touched, so a teacher reading off a worksheet keeps their
  // eyes on the paper rather than on the screen.
  useEffect(() => {
    if (active === null) return;
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      if (target !== null && /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) return;
      if (active === null) return;
      if (event.key === "r" || event.key === "R") addOutcome(active, true);
      if (event.key === "w" || event.key === "W") addOutcome(active, false);
    }
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
    };
  }, [active, addOutcome]);

  async function save() {
    const usable = drafts.filter((draft) => draft.outcomes.length > 0);
    if (usable.length === 0 || busy) return;
    setBusy(true);
    setError(null);
    try {
      await recordAttempts(code, usable);
      setDrafts([]);
      setActive(null);
      await onSaved();
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Could not save");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.entry}>
      <p className={styles.entryNote}>
        Enter them in order. Later answers weigh more than earlier ones.
      </p>

      {picking ? (
        <div className={styles.picker}>
          <SearchList
            label="Which concept?"
            options={componentIds.map((id) => ({ id, label: readable(id), detail: id }))}
            selected={null}
            onSelect={(id) => {
              setPicking(false);
              setActive(id);
              setDrafts((current) =>
                current.some((draft) => draft.componentId === id)
                  ? current
                  : [...current, { componentId: id, outcomes: [] }],
              );
            }}
            placeholder="Search all 835 concepts…"
            emptyMessage="No concept matches that."
          />
          <button
            className={styles.ghost}
            type="button"
            onClick={() => {
              setPicking(false);
            }}
          >
            Cancel
          </button>
        </div>
      ) : (
        <button
          className={styles.addConcept}
          type="button"
          onClick={() => {
            setPicking(true);
          }}
        >
          + Add a concept
        </button>
      )}

      <ul className={styles.drafts}>
        {drafts.map((draft) => {
          const right = draft.outcomes.filter(Boolean).length;
          const isActive = draft.componentId === active;
          return (
            <li
              key={draft.componentId}
              className={cx(styles.draft, isActive && styles.draftActive)}
              onFocus={() => {
                setActive(draft.componentId);
              }}
              onClick={() => {
                setActive(draft.componentId);
              }}
            >
              <div className={styles.draftHead}>
                <span className={styles.conceptName}>{readable(draft.componentId)}</span>
                <span className={styles.tally}>
                  {draft.outcomes.length === 0
                    ? "nothing yet"
                    : `${right.toString()} of ${draft.outcomes.length.toString()} right`}
                </span>
                <button
                  className={styles.ghost}
                  type="button"
                  onClick={() => {
                    setDrafts((current) =>
                      current.filter((entry) => entry.componentId !== draft.componentId),
                    );
                  }}
                >
                  Remove
                </button>
              </div>

              <ol className={styles.strip} aria-label="Answers in order">
                {draft.outcomes.map((correct, index) => (
                  <li
                    // Position is the identity: an ordered sequence with no id of its own.
                    key={index}
                    className={cx(styles.pip, correct ? styles.pipRight : styles.pipWrong)}
                  >
                    <span className={styles.pipGlyph} aria-hidden="true">
                      {correct ? "✓" : "✕"}
                    </span>
                    <span className="visually-hidden">
                      {index + 1}: {correct ? "right" : "wrong"}
                    </span>
                  </li>
                ))}
                {draft.outcomes.length === 0 ? (
                  <li className={styles.pipEmpty}>no answers recorded yet</li>
                ) : null}
              </ol>

              <div className={styles.answerButtons}>
                <button
                  className={cx(styles.answer, styles.answerRight)}
                  type="button"
                  onClick={() => {
                    addOutcome(draft.componentId, true);
                  }}
                >
                  <span aria-hidden="true">✓</span> Right
                  {isActive ? <kbd className={styles.kbd}>R</kbd> : null}
                </button>
                <button
                  className={cx(styles.answer, styles.answerWrong)}
                  type="button"
                  onClick={() => {
                    addOutcome(draft.componentId, false);
                  }}
                >
                  <span aria-hidden="true">✕</span> Wrong
                  {isActive ? <kbd className={styles.kbd}>W</kbd> : null}
                </button>
                <button
                  className={styles.ghost}
                  type="button"
                  disabled={draft.outcomes.length === 0}
                  onClick={() => {
                    setDrafts((current) =>
                      current.map((entry) =>
                        entry.componentId === draft.componentId
                          ? { ...entry, outcomes: entry.outcomes.slice(0, -1) }
                          : entry,
                      ),
                    );
                  }}
                >
                  Undo
                </button>
              </div>
            </li>
          );
        })}
      </ul>

      {total > 0 ? (
        <div className={styles.saveBar}>
          <button className={styles.primary} type="button" disabled={busy} onClick={() => void save()}>
            {busy ? "Saving…" : `Save ${total.toString()} answer${total === 1 ? "" : "s"}`}
          </button>
          <span className={styles.saveNote}>
            Saved answers cannot be edited. A correction is another answer.
          </span>
        </div>
      ) : null}

      {error !== null ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

/**
 * Entering a score out of a total.
 *
 * The check runs before the save, because a mark records how many answers were right and never
 * the order — and BKT weighs later answers more heavily, so a middling mark is consistent with
 * two opposite conclusions. Warning after the write would be too late to act on.
 */
function MarksEntry({
  code,
  componentIds,
  onSaved,
}: {
  readonly code: string;
  readonly componentIds: readonly string[];
  readonly onSaved: () => Promise<void>;
}) {
  const [componentId, setComponentId] = useState<string | null>(null);
  const [score, setScore] = useState("");
  const [outOf, setOutOf] = useState("10");
  const [checked, setChecked] = useState<MarkBounds | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const scoreValue = Number.parseInt(score, 10);
  const outOfValue = Number.parseInt(outOf, 10);
  const usable =
    componentId !== null &&
    Number.isInteger(scoreValue) &&
    Number.isInteger(outOfValue) &&
    outOfValue >= 1 &&
    scoreValue >= 0 &&
    scoreValue <= outOfValue;

  function reset() {
    setChecked(null);
    setSaved(null);
  }

  async function check() {
    if (!usable || busy) return;
    setBusy(true);
    setError(null);
    setSaved(null);
    try {
      const result = await recordMarks(
        code,
        [{ componentId, score: scoreValue, outOf: outOfValue }],
        { dryRun: true },
      );
      setChecked(result.bounds[0] ?? null);
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Could not check that mark");
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    if (!usable || busy) return;
    setBusy(true);
    setError(null);
    try {
      const result = await recordMarks(code, [
        { componentId, score: scoreValue, outOf: outOfValue },
      ]);
      setSaved(
        `Saved as ${result.attemptsDerived.toString()} answers at ${readable(componentId)}.`,
      );
      setChecked(null);
      setScore("");
      await onSaved();
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Could not save that mark");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.entry}>
      <SearchList
        label="Which concept?"
        options={componentIds.map((id) => ({ id, label: readable(id), detail: id }))}
        selected={componentId}
        onSelect={(id) => {
          setComponentId(id);
          reset();
        }}
        placeholder="Search all 835 concepts…"
        emptyMessage="No concept matches that."
      />

      <div className={styles.markRow}>
        <label className={styles.markField}>
          <span className={styles.markLabel}>Scored</span>
          <input
            className={styles.markInput}
            inputMode="numeric"
            value={score}
            onChange={(event) => {
              setScore(event.target.value);
              reset();
            }}
            placeholder="7"
          />
        </label>
        <span className={styles.outOf}>out of</span>
        <label className={styles.markField}>
          <span className={styles.markLabel}>Total</span>
          <input
            className={styles.markInput}
            inputMode="numeric"
            value={outOf}
            onChange={(event) => {
              setOutOf(event.target.value);
              reset();
            }}
            placeholder="10"
          />
        </label>
        <button
          className={styles.primary}
          type="button"
          disabled={!usable || busy}
          onClick={() => void check()}
        >
          {busy ? "Working…" : "What does this tell us?"}
        </button>
      </div>

      {checked === null ? null : (
        <div className={cx(styles.reading, checked.tooAmbiguous && styles.readingAmbiguous)}>
          <p className={styles.readingHead}>
            <span className={styles.readingChip}>
              <span aria-hidden="true">{checked.tooAmbiguous ? "▲" : "✓"}</span>
              {checked.tooAmbiguous ? "Cannot settle it" : "Clear enough"}
            </span>
            <span className={styles.readingScore}>
              {checked.score} of {checked.outOf}
            </span>
          </p>

          <MarkRangeGauge
            lowest={checked.lowest}
            highest={checked.highest}
            assumed={checked.assumed}
            threshold={THRESHOLD}
          />

          <p className={styles.readingBody}>
            {checked.tooAmbiguous ? (
              <>
                A mark does not record the order, and later answers weigh more. Saving uses{" "}
                <strong>{(checked.assumed * 100).toFixed(0)}%</strong>.{" "}
                <strong>If you know the order, enter the answers one by one instead.</strong>
              </>
            ) : (
              <>
                Order barely matters here. Saving uses{" "}
                <strong>{(checked.assumed * 100).toFixed(0)}%</strong>.
              </>
            )}
          </p>

          <button className={styles.primary} type="button" disabled={busy} onClick={() => void save()}>
            {busy ? "Saving…" : "Save this mark anyway"}
          </button>

          <AskModel
            topic="mark_bounds"
            label="What can this mark actually tell me?"
            facts={{
              concept: componentId ?? checked.componentId,
              mark: `${String(checked.score)} out of ${String(checked.outOf)}`,
              "lowest estimate this mark allows": `${(checked.lowest * 100).toFixed(0)}%`,
              "highest estimate this mark allows": `${(checked.highest * 100).toFixed(0)}%`,
              "estimate that will be saved": `${(checked.assumed * 100).toFixed(0)}%`,
              "mastery threshold, meaning an estimate at or above this counts as learned": `${(THRESHOLD * 100).toFixed(0)}%`,
              "too wide to settle mastery": checked.tooAmbiguous ? "yes" : "no",
              "why the range exists":
                "a mark records how many answers were right but not their order, and later answers weigh more",
            }}
          />
        </div>
      )}

      {saved !== null ? (
        <p className={styles.savedNote}>
          <span aria-hidden="true">✓</span> {saved}
        </p>
      ) : null}
      {error !== null ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

function EvidencePanel({ evidence }: { readonly evidence: LearnerEvidence }) {
  return (
    <Card
      title="What is on file"
      subtitle="Answers a diagnosis has already used are not offered to the next one"
    >
      <div className={styles.tiles}>
        <StatTile label="Answers recorded" value={evidence.totalRecorded.toString()} />
        <StatTile
          label="Still usable"
          value={evidence.totalUnseen.toString()}
          note={evidence.totalUnseen === 0 ? "a diagnosis has nothing left to ask" : "unused"}
          tone={evidence.totalUnseen === 0 ? "warning" : "neutral"}
        />
        <StatTile
          label="Concepts covered"
          value={evidence.concepts.length.toString()}
          note="of 835 in the graph"
        />
      </div>

      <ul className={styles.evidence}>
        {evidence.concepts.map((entry) => {
          const share = entry.recorded === 0 ? 0 : entry.correct / entry.recorded;
          return (
            <li key={entry.componentId}>
              <span className={styles.conceptName}>{readable(entry.componentId)}</span>
              <span className={styles.evidenceBar} aria-hidden="true">
                <span
                  className={styles.evidenceFill}
                  style={{ width: `${(share * 100).toFixed(1)}%` }}
                />
              </span>
              <span className={styles.counts}>
                {entry.correct} of {entry.recorded} right
              </span>
              <span className={cx(styles.counts, entry.unseen === 0 && styles.spent)}>
                {entry.unseen} usable
              </span>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}

function DiagnoseControl({
  code,
  componentIds,
  onDiagnosed,
}: {
  readonly code: string;
  readonly componentIds: readonly string[];
  readonly onDiagnosed: (result: Diagnosis) => void;
}) {
  const [failed, setFailed] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    if (failed === null || busy) return;
    setBusy(true);
    setError(null);
    try {
      onDiagnosed(await diagnoseLearner(code, failed));
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Could not run the diagnosis");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.entry}>
      <SearchList
        label="Concept they got stuck on"
        options={componentIds.map((id) => ({ id, label: readable(id), detail: id }))}
        selected={failed}
        onSelect={setFailed}
        placeholder="Search concepts…"
        emptyMessage="No concept matches that."
      />
      <button
        className={styles.primary}
        type="button"
        disabled={failed === null || busy}
        onClick={() => void run()}
      >
        {busy ? "Walking back…" : "Find what to teach"}
      </button>
      {error !== null ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

function DiagnosisResult({ diagnosis }: { readonly diagnosis: Diagnosis }) {
  const gap = diagnosis.gapComponentId;
  const unevidenced = diagnosis.unevidenced.length;

  return (
    <Card title="What to teach next">
      {gap === null ? (
        <p className={styles.conclusion}>
          Everything checked came back already learned. This failure was not caused by a missing
          prerequisite on this path.
        </p>
      ) : (
        <p className={styles.conclusion}>
          Start with <strong className={styles.gapName}>{readable(gap)}</strong>
        </p>
      )}

      {gap !== null && !diagnosis.gapRestedOnEvidence ? (
        <div className={styles.caution}>
          <p className={styles.cautionHead}>
            <span aria-hidden="true">▲</span> Nothing has been recorded at that concept
          </p>
          <p>
            Its number is what an average learner scores, not a measurement of this one. Record
            some answers there and run this again before acting.
          </p>
        </div>
      ) : null}

      <div className={styles.tiles}>
        <StatTile label="Concepts checked" value={diagnosis.visited.toString()} />
        <StatTile
          label="Answers used"
          value={diagnosis.probesServed.toString()}
          note={diagnosis.budgetExhausted ? "ran out of budget" : "within budget"}
          tone={diagnosis.budgetExhausted ? "warning" : "neutral"}
        />
        <StatTile
          label="Had nothing recorded"
          value={unevidenced.toString()}
          note="of the concepts checked"
          tone={unevidenced > 0 ? "warning" : "good"}
        />
        <StatTile
          label="Verdicts on thin evidence"
          value={diagnosis.weakVerdicts.toString()}
          note="questions that barely separate knowing from guessing"
          tone={diagnosis.weakVerdicts > 0 ? "warning" : "good"}
          title="The gap between how often a knower answers correctly and how often a non-knower does. Where it is small, no number of questions settles the verdict."
        />
      </div>

      {unevidenced > 0 ? (
        <div className={styles.todo}>
          <h3 className={styles.todoHead}>Record answers at these</h3>
          <ul className={styles.todoList}>
            {diagnosis.unevidenced.map((componentId) => (
              <li key={componentId}>{readable(componentId)}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <h3 className={styles.subheading}>The walk, in order</h3>
      <ul className={styles.steps}>
        {diagnosis.steps.map((step) => (
          <li
            key={step.componentId}
            className={cx(styles.walkStep, step.componentId === gap && styles.walkGap)}
          >
            <span className={styles.conceptName}>{readable(step.componentId)}</span>
            <span className={styles.counts}>
              {(step.prior * 100).toFixed(0)}% → {(step.posterior * 100).toFixed(0)}%
            </span>
            <span className={styles.counts}>
              {step.probesServed === 0
                ? "no answers on file"
                : `${step.probesServed.toString()} used`}
            </span>
            <span className={styles.verdict}>
              {step.probesServed === 0 ? "not assessed" : step.mastered ? "knows it" : "does not"}
            </span>
          </li>
        ))}
      </ul>

      <p className={styles.footnote}>
        {diagnosis.banked
          ? "Saved. It will seed their next session."
          : "Dry run. Nothing was saved."}
      </p>
    </Card>
  );
}
