/**
 * Where the evidence goes in.
 *
 * Everything else in this system is derived. The posterior, the backward walk, the Concept
 * Bank, the journey and every figure on the evaluation screen are all computed from one thing:
 * whether a learner got a question right or wrong. This is the only screen that puts that in.
 *
 * The teacher asks their own questions, from their own worksheet, and records the outcome per
 * concept. Order matters and the screen says so: the estimate is updated one answer at a time,
 * so the same four outcomes in a different order end somewhere slightly different.
 */

import { useEffect, useMemo, useState } from "react";

import {
  diagnoseLearner,
  fetchGraph,
  fetchLearnerEvidence,
  fetchRegisteredLearners,
  recordAttempts,
} from "@shared/api/client";
import type {
  Diagnosis,
  LearnerEvidence,
  RegisteredLearner,
} from "@shared/api/contracts";
import { cx } from "@shared/lib/cx";
import { Card } from "@shared/ui/Card";
import { Explain } from "@shared/ui/Explain";
import { SearchList } from "@shared/ui/SearchList";
import { StatTile } from "@shared/ui/StatTile";

import styles from "./RecordPage.module.css";

interface Draft {
  readonly componentId: string;
  readonly outcomes: readonly boolean[];
}

export function RecordPage() {
  const [learners, setLearners] = useState<readonly RegisteredLearner[]>([]);
  const [componentIds, setComponentIds] = useState<readonly string[]>([]);
  const [code, setCode] = useState<string | null>(null);
  const [evidence, setEvidence] = useState<LearnerEvidence | null>(null);
  const [drafts, setDrafts] = useState<readonly Draft[]>([]);
  const [picking, setPicking] = useState<string | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [diagnosis, setDiagnosis] = useState<Diagnosis | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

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

  useEffect(() => {
    if (code === null) return;
    setDiagnosis(null);
    void fetchLearnerEvidence(code)
      .then(setEvidence)
      .catch(() => {
        setEvidence(null);
      });
  }, [code]);

  const totalOutcomes = useMemo(
    () => drafts.reduce((sum, draft) => sum + draft.outcomes.length, 0),
    [drafts],
  );

  function addConcept(componentId: string) {
    setPicking(null);
    if (drafts.some((draft) => draft.componentId === componentId)) return;
    setDrafts((current) => [...current, { componentId, outcomes: [] }]);
  }

  function addOutcome(componentId: string, correct: boolean) {
    setDrafts((current) =>
      current.map((draft) =>
        draft.componentId === componentId
          ? { ...draft, outcomes: [...draft.outcomes, correct] }
          : draft,
      ),
    );
  }

  function undoLast(componentId: string) {
    setDrafts((current) =>
      current.map((draft) =>
        draft.componentId === componentId
          ? { ...draft, outcomes: draft.outcomes.slice(0, -1) }
          : draft,
      ),
    );
  }

  function removeConcept(componentId: string) {
    setDrafts((current) => current.filter((draft) => draft.componentId !== componentId));
  }

  async function save() {
    if (code === null || busy) return;
    const usable = drafts.filter((draft) => draft.outcomes.length > 0);
    if (usable.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      await recordAttempts(code, usable);
      setDrafts([]);
      setEvidence(await fetchLearnerEvidence(code));
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Could not save");
    } finally {
      setBusy(false);
    }
  }

  async function diagnose() {
    if (code === null || failed === null || busy) return;
    setBusy(true);
    setError(null);
    try {
      const result = await diagnoseLearner(code, failed);
      setDiagnosis(result);
      setEvidence(await fetchLearnerEvidence(code));
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Could not run the diagnosis");
      setDiagnosis(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.page}>
      <Card title="Whose answers are these?" subtitle="Only registered learners appear here">
        {learners.length === 0 ? (
          <p className={styles.empty}>
            No learner is registered yet. Add one on the &ldquo;Add a learner&rdquo; screen
            first.
          </p>
        ) : (
          <SearchList
            label="Learner"
            options={learners.map((learner) => ({
              id: learner.code,
              label: learner.code,
              detail: `${learner.yearGroup}${learner.classLabel !== "" ? ` · ${learner.classLabel}` : ""}`,
            }))}
            selected={code}
            onSelect={setCode}
            placeholder="Search learners…"
            emptyMessage="No learner matches that."
          />
        )}
      </Card>

      {code === null ? null : (
        <>
          <Card
            title="Record what they answered"
            subtitle="One concept at a time, in the order the learner answered"
          >
            <p className={styles.guide}>
              Ask your own questions, then mark each answer here. Order matters: the estimate is
              updated one answer at a time, so four answers entered in a different order do not
              end in quite the same place.
            </p>

            {picking === null ? (
              <button
                className={styles.secondary}
                type="button"
                onClick={() => {
                  setPicking("");
                }}
              >
                + Add a concept
              </button>
            ) : (
              <div className={styles.picker}>
                <SearchList
                  label="Which concept were they answering on?"
                  options={componentIds.map((id) => ({
                    id,
                    label: id.replace(/_/g, " "),
                    detail: id,
                  }))}
                  selected={null}
                  onSelect={addConcept}
                  placeholder="Search all 835 concepts…"
                  emptyMessage="No concept matches that."
                />
                <button
                  className={styles.ghost}
                  type="button"
                  onClick={() => {
                    setPicking(null);
                  }}
                >
                  Cancel
                </button>
              </div>
            )}

            {drafts.length === 0 ? null : (
              <ul className={styles.drafts}>
                {drafts.map((draft) => (
                  <li key={draft.componentId} className={styles.draft}>
                    <div className={styles.draftHead}>
                      <span className={styles.conceptName}>
                        {draft.componentId.replace(/_/g, " ")}
                      </span>
                      <button
                        className={styles.ghost}
                        type="button"
                        onClick={() => {
                          removeConcept(draft.componentId);
                        }}
                      >
                        Remove
                      </button>
                    </div>

                    <div className={styles.marks}>
                      {draft.outcomes.map((correct, index) => (
                        <span
                          // Position is the identity here: these are an ordered sequence of
                          // outcomes with no id of their own, and reordering is not possible.
                          key={index}
                          className={cx(styles.mark, correct ? styles.right : styles.wrong)}
                        >
                          {correct ? "✓" : "✗"}
                        </span>
                      ))}
                      {draft.outcomes.length === 0 ? (
                        <span className={styles.noneYet}>no answers recorded yet</span>
                      ) : null}
                    </div>

                    <div className={styles.buttons}>
                      <button
                        className={cx(styles.answer, styles.rightButton)}
                        type="button"
                        onClick={() => {
                          addOutcome(draft.componentId, true);
                        }}
                      >
                        Got it right
                      </button>
                      <button
                        className={cx(styles.answer, styles.wrongButton)}
                        type="button"
                        onClick={() => {
                          addOutcome(draft.componentId, false);
                        }}
                      >
                        Got it wrong
                      </button>
                      <button
                        className={styles.ghost}
                        type="button"
                        disabled={draft.outcomes.length === 0}
                        onClick={() => {
                          undoLast(draft.componentId);
                        }}
                      >
                        Undo last
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}

            {totalOutcomes > 0 ? (
              <div className={styles.saveRow}>
                <button className={styles.primary} type="button" disabled={busy} onClick={() => void save()}>
                  {busy ? "Saving…" : `Save ${totalOutcomes.toString()} answer${totalOutcomes === 1 ? "" : "s"}`}
                </button>
                <span className={styles.saveNote}>
                  Saved answers cannot be edited. A correction is recorded as another answer, so
                  the history always explains the numbers beside it.
                </span>
              </div>
            ) : null}
          </Card>

          {evidence === null ? null : (
            <Card
              title="What is on file for this learner"
              subtitle="Answers already used by a diagnosis are not offered to the next one"
            >
              <div className={styles.tiles}>
                <StatTile
                  label="Answers recorded"
                  value={evidence.totalRecorded.toString()}
                  note="across every concept"
                />
                <StatTile
                  label="Still usable"
                  value={evidence.totalUnseen.toString()}
                  note="not yet consumed by a diagnosis"
                  tone={evidence.totalUnseen === 0 ? "warning" : "neutral"}
                />
                <StatTile
                  label="Concepts covered"
                  value={evidence.concepts.length.toString()}
                  note="of 835 in the graph"
                />
              </div>

              {evidence.concepts.length === 0 ? (
                <p className={styles.empty}>
                  Nothing recorded yet. A diagnosis needs answers to work from; without them it
                  can only report population averages.
                </p>
              ) : (
                <ul className={styles.evidence}>
                  {evidence.concepts.map((entry) => (
                    <li key={entry.componentId}>
                      <span className={styles.conceptName}>
                        {entry.componentId.replace(/_/g, " ")}
                      </span>
                      <span className={styles.counts}>
                        {entry.correct} right of {entry.recorded}
                      </span>
                      <span
                        className={cx(styles.counts, entry.unseen === 0 && styles.spent)}
                      >
                        {entry.unseen} still usable
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          )}

          <Card
            title="Run a diagnosis"
            subtitle="Walk back from what they failed, using the answers above"
          >
            <SearchList
              label="Concept the learner got stuck on"
              options={componentIds.map((id) => ({
                id,
                label: id.replace(/_/g, " "),
                detail: id,
              }))}
              selected={failed}
              onSelect={setFailed}
              placeholder="Search concepts…"
              emptyMessage="No concept matches that."
            />
            <button
              className={styles.primary}
              type="button"
              disabled={failed === null || busy}
              onClick={() => void diagnose()}
            >
              {busy ? "Working…" : "Find what to teach"}
            </button>
          </Card>

          {diagnosis === null ? null : <DiagnosisResult diagnosis={diagnosis} />}
        </>
      )}

      {error !== null ? <p className={styles.error}>{error}</p> : null}
    </div>
  );
}

function DiagnosisResult({ diagnosis }: { readonly diagnosis: Diagnosis }) {
  const gap = diagnosis.gapComponentId;

  return (
    <Card title="What to teach next">
      {gap === null ? (
        <p className={styles.conclusion}>
          Everything checked came back already learned. This failure was not caused by a missing
          prerequisite on this path.
        </p>
      ) : (
        <p className={styles.conclusion}>
          Start with <strong>{gap.replace(/_/g, " ")}</strong>.
        </p>
      )}

      {/* The single most important qualification on this screen. Without it a teacher reads a
          population prior as a measurement of the child in front of them. */}
      {gap !== null && !diagnosis.gapRestedOnEvidence ? (
        <p className={styles.caution}>
          <span aria-hidden="true">▲</span>
          <span>
            <strong>Nothing has been recorded at that concept for this learner.</strong> The
            number behind it is what an average learner scores, not a measurement of this one.
            The walk is not wrong to stop there — it had nothing better to go on — but record
            some answers at it and run this again before acting.
          </span>
        </p>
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
          value={diagnosis.unevidenced.length.toString()}
          note="of the concepts checked"
          tone={diagnosis.unevidenced.length > 0 ? "warning" : "good"}
        />
        <StatTile
          label="Verdicts on thin evidence"
          value={diagnosis.weakVerdicts.toString()}
          note="the questions barely separate knowing from guessing"
          tone={diagnosis.weakVerdicts > 0 ? "warning" : "good"}
        />
      </div>

      {diagnosis.unevidenced.length > 0 ? (
        <div className={styles.todo}>
          <h3>Record answers at these to get a firmer result</h3>
          <ul>
            {diagnosis.unevidenced.map((componentId) => (
              <li key={componentId}>{componentId.replace(/_/g, " ")}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <h3 className={styles.subheading}>The walk, in order</h3>
      <ul className={styles.steps}>
        {diagnosis.steps.map((step) => (
          <li key={step.componentId} className={cx(step.componentId === gap && styles.gapStep)}>
            <span className={styles.conceptName}>{step.componentId.replace(/_/g, " ")}</span>
            <span className={styles.counts}>
              {(step.prior * 100).toFixed(0)}% → {(step.posterior * 100).toFixed(0)}%
            </span>
            <span className={styles.counts}>
              {step.probesServed === 0
                ? "no answers on file"
                : `${step.probesServed.toString()} answer${step.probesServed === 1 ? "" : "s"} used`}
            </span>
            <span className={styles.verdict}>
              {step.probesServed === 0 ? (
                <Explain term="unassessed">not assessed</Explain>
              ) : step.mastered ? (
                "knows it"
              ) : (
                "does not"
              )}
            </span>
          </li>
        ))}
      </ul>

      <p className={styles.footnote}>
        {diagnosis.banked
          ? "This is saved to the learner's record and will seed their next session."
          : "This was a dry run and changed nothing."}
      </p>
    </Card>
  );
}
