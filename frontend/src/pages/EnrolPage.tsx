/**
 * Where a learner enters the system.
 *
 * The design problem here is not the form — four fields is not hard. It is trust. A teacher is
 * being asked to put a child into a computer, and the honest answer to "what are you keeping
 * about them" is "almost nothing". Saying that in a paragraph is weak; showing it is not.
 *
 * So the form is paired with a live record card that fills in as they type, listing what is
 * stored and, beneath it, what is not. The absent fields are named explicitly. By the time
 * someone presses Add, they have watched the whole record being built and can see there is no
 * room in it for a name.
 */

import { type FormEvent, useEffect, useState } from "react";

import { fetchRegisteredLearners, registerLearner } from "@shared/api/client";
import type { RegisteredLearner, YearGroup } from "@shared/api/contracts";
import { cx } from "@shared/lib/cx";
import { Card } from "@shared/ui/Card";

import styles from "./EnrolPage.module.css";

const YEARS: readonly YearGroup[] = ["S1", "S2", "S3"];
const NEVER_STORED = ["Name", "Date of birth", "School", "Guardian", "Address", "Phone"];

export function EnrolPage() {
  const [learners, setLearners] = useState<readonly RegisteredLearner[]>([]);
  const [code, setCode] = useState("");
  const [yearGroup, setYearGroup] = useState<YearGroup>("S1");
  const [classLabel, setClassLabel] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [justAdded, setJustAdded] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchRegisteredLearners()
      .then((found) => {
        if (!cancelled) setLearners(found);
      })
      .catch((cause: unknown) => {
        if (!cancelled) setError(cause instanceof Error ? cause.message : "Could not load");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const trimmed = code.trim();
  const hasSpace = trimmed.includes(" ");
  const ready = trimmed !== "" && !hasSpace && !saving;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready) return;
    setSaving(true);
    setError(null);
    try {
      const learner = await registerLearner({ code, yearGroup, classLabel, note });
      setLearners((current) => [...current, learner].sort((a, b) => a.code.localeCompare(b.code)));
      setJustAdded(learner.code);
      setCode("");
      setClassLabel("");
      setNote("");
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Could not add that learner");
      setJustAdded(null);
    } finally {
      setSaving(false);
    }
  }

  const byYear = YEARS.map((year) => ({
    year,
    members: learners.filter((learner) => learner.yearGroup === year),
  })).filter((group) => group.members.length > 0);

  return (
    <div className={styles.page}>
      <div className={styles.split}>
        <Card title="Add a learner" subtitle="Four fields, none of which identify them">
          <form className={styles.form} onSubmit={(event) => void submit(event)}>
            <label className={styles.field}>
              <span className={styles.label}>Learner code</span>
              <input
                className={cx(styles.input, styles.codeInput, hasSpace && styles.inputBad)}
                value={code}
                onChange={(event) => {
                  setCode(event.target.value);
                }}
                placeholder="RP-S1-001"
                aria-invalid={hasSpace}
                autoFocus
              />
              <span className={cx(styles.help, hasSpace && styles.helpBad)}>
                {hasSpace
                  ? "No spaces — a stray space is invisible and makes a second learner."
                  : "Whatever your own register calls them."}
              </span>
            </label>

            <fieldset className={styles.years}>
              <legend className={styles.label}>Year</legend>
              <div className={styles.segmented}>
                {YEARS.map((year) => (
                  <button
                    key={year}
                    type="button"
                    className={cx(styles.segment, yearGroup === year && styles.segmentOn)}
                    aria-pressed={yearGroup === year}
                    onClick={() => {
                      setYearGroup(year);
                    }}
                  >
                    {year}
                  </button>
                ))}
              </div>
            </fieldset>

            <label className={styles.field}>
              <span className={styles.label}>
                Class <span className={styles.optional}>optional</span>
              </span>
              <input
                className={styles.input}
                value={classLabel}
                onChange={(event) => {
                  setClassLabel(event.target.value);
                }}
                placeholder="1A"
              />
            </label>

            <label className={styles.field}>
              <span className={styles.label}>
                Note <span className={styles.optional}>optional</span>
              </span>
              <input
                className={styles.input}
                value={note}
                onChange={(event) => {
                  setNote(event.target.value);
                }}
                placeholder="Joined mid-term"
              />
              <span className={styles.help}>
                Anything useful that would not identify them to a stranger.
              </span>
            </label>

            <button className={styles.primary} type="submit" disabled={!ready}>
              {saving ? "Adding…" : "Add learner"}
            </button>
          </form>

          {error !== null ? (
            <p className={styles.error} role="alert">
              {error}
            </p>
          ) : null}
          {justAdded !== null && error === null ? (
            <p className={styles.added}>
              <span aria-hidden="true">✓</span>
              <span>
                <strong>{justAdded}</strong> added. Record what they answered on the Record
                answers screen.
              </span>
            </p>
          ) : null}
        </Card>

        {/* The privacy claim, shown rather than asserted. */}
        <aside className={styles.record} aria-label="What will be stored">
          <p className={styles.recordHeading}>The whole record</p>
          <dl className={styles.recordFields}>
            <div>
              <dt>Code</dt>
              <dd className={cx(styles.recordValue, trimmed === "" && styles.recordEmpty)}>
                {trimmed === "" ? "—" : trimmed}
              </dd>
            </div>
            <div>
              <dt>Year</dt>
              <dd className={styles.recordValue}>{yearGroup}</dd>
            </div>
            <div>
              <dt>Class</dt>
              <dd className={cx(styles.recordValue, classLabel === "" && styles.recordEmpty)}>
                {classLabel === "" ? "—" : classLabel}
              </dd>
            </div>
            <div>
              <dt>Note</dt>
              <dd className={cx(styles.recordValue, note === "" && styles.recordEmpty)}>
                {note === "" ? "—" : note}
              </dd>
            </div>
            <div>
              <dt>Added</dt>
              <dd className={styles.recordValue}>today</dd>
            </div>
          </dl>

          <p className={styles.recordHeading}>Never stored</p>
          <ul className={styles.never}>
            {NEVER_STORED.map((field) => (
              <li key={field}>
                <span aria-hidden="true">✕</span> {field}
              </li>
            ))}
          </ul>
          <p className={styles.lawNote}>
            There is no field for any of these — not hidden, not optional, absent. Which child a
            code belongs to stays in your own register. That is what Rwanda&rsquo;s Law No.
            058/2021 means by collecting no more than the purpose needs.
          </p>
        </aside>
      </div>

      <Card
        title="Registered learners"
        subtitle={
          learners.length === 1 ? "1 on file" : `${learners.length.toString()} on file`
        }
      >
        {learners.length === 0 ? (
          <p className={styles.empty}>
            Nobody registered yet. The learners already in the system come from the Junyi
            dataset and are not part of this register.
          </p>
        ) : (
          <div className={styles.groups}>
            {byYear.map((group) => (
              <section key={group.year} className={styles.group}>
                <h3 className={styles.groupHeading}>
                  {group.year}
                  <span className={styles.groupCount}>{group.members.length}</span>
                </h3>
                <ul className={styles.list}>
                  {group.members.map((learner) => (
                    <li key={learner.code} className={styles.row}>
                      <span className={styles.rowCode}>{learner.code}</span>
                      {learner.classLabel !== "" ? (
                        <span className={styles.chip}>{learner.classLabel}</span>
                      ) : null}
                      {learner.note !== "" ? (
                        <span className={styles.rowNote}>{learner.note}</span>
                      ) : null}
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
