/**
 * Where a learner enters the system.
 *
 * The form asks for a code, a year and a class, and nothing else. There is no name field, no
 * date of birth and no school, because the system computes over none of them and a field that
 * exists will eventually be filled in. The screen says so plainly rather than leaving a
 * teacher to wonder what was left out by accident.
 */

import { type FormEvent, useEffect, useState } from "react";

import { fetchRegisteredLearners, registerLearner } from "@shared/api/client";
import type { RegisteredLearner, YearGroup } from "@shared/api/contracts";
import { Card } from "@shared/ui/Card";
import { StatTile } from "@shared/ui/StatTile";

import styles from "./EnrolPage.module.css";

const YEARS: readonly YearGroup[] = ["S1", "S2", "S3"];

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

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (code.trim() === "" || saving) return;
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
      setError(cause instanceof Error ? cause.message : "Could not register that learner");
      setJustAdded(null);
    } finally {
      setSaving(false);
    }
  }

  const byYear = YEARS.map((year) => ({
    year,
    count: learners.filter((learner) => learner.yearGroup === year).length,
  }));

  return (
    <div className={styles.page}>
      <Card
        title="Add a learner"
        subtitle="A code you choose, and the class they are in. Nothing that identifies them."
      >
        <form className={styles.form} onSubmit={(event) => void submit(event)}>
          <label className={styles.field}>
            <span>Learner code</span>
            <input
              value={code}
              onChange={(event) => {
                setCode(event.target.value);
              }}
              placeholder="e.g. RP-S1-001"
              required
              autoFocus
            />
            <small>No spaces. This is how the system will refer to them everywhere.</small>
          </label>

          <label className={styles.field}>
            <span>Year</span>
            <select
              value={yearGroup}
              onChange={(event) => {
                setYearGroup(event.target.value as YearGroup);
              }}
            >
              {YEARS.map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
            </select>
          </label>

          <label className={styles.field}>
            <span>Class</span>
            <input
              value={classLabel}
              onChange={(event) => {
                setClassLabel(event.target.value);
              }}
              placeholder="e.g. 1A"
            />
            <small>Optional.</small>
          </label>

          <label className={styles.fieldWide}>
            <span>Note</span>
            <input
              value={note}
              onChange={(event) => {
                setNote(event.target.value);
              }}
              placeholder="e.g. joined mid-term"
            />
            <small>Optional. Do not put anything here that would identify the learner.</small>
          </label>

          <button className={styles.primary} type="submit" disabled={code.trim() === "" || saving}>
            {saving ? "Adding…" : "Add learner"}
          </button>
        </form>

        {error !== null ? <p className={styles.error}>{error}</p> : null}
        {justAdded !== null && error === null ? (
          <p className={styles.added}>
            <span aria-hidden="true">✓</span> {justAdded} added. Record what they answered on the
            next screen.
          </p>
        ) : null}

        <div className={styles.privacy}>
          <h3>What is kept, and what is not</h3>
          <p>
            <strong>Kept:</strong> the code you chose, the year, the class, the note, and the
            date. <strong>Not kept:</strong> name, date of birth, school, or any contact detail.
          </p>
          <p>
            The link between a code and a child stays in your own register and never reaches
            this system. That is deliberate: it means a learner&rsquo;s record can be shown on a
            projector, and it is what Rwanda&rsquo;s Law No. 058/2021 asks for when it says to
            collect no more than the purpose needs.
          </p>
        </div>
      </Card>

      <Card title="Registered learners" subtitle={`${learners.length.toString()} on file`}>
        {learners.length === 0 ? (
          <p className={styles.empty}>
            Nobody registered yet. Add the first above; the learners already in the system come
            from the Junyi dataset and are not part of this register.
          </p>
        ) : (
          <>
            <div className={styles.tiles}>
              {byYear.map((entry) => (
                <StatTile
                  key={entry.year}
                  label={`Year ${entry.year}`}
                  value={entry.count.toString()}
                  note={entry.count === 1 ? "learner" : "learners"}
                />
              ))}
            </div>
            <ul className={styles.list}>
              {learners.map((learner) => (
                <li key={learner.code}>
                  <span className={styles.code}>{learner.code}</span>
                  <span className={styles.where}>
                    {learner.yearGroup}
                    {learner.classLabel !== "" ? ` · ${learner.classLabel}` : ""}
                  </span>
                  {learner.note !== "" ? (
                    <span className={styles.note}>{learner.note}</span>
                  ) : null}
                </li>
              ))}
            </ul>
          </>
        )}
      </Card>
    </div>
  );
}
