/**
 * What produced a result, attached to the result.
 *
 * The charter's rule is that every number in the thesis comes from a re-runnable script and
 * carries its commit, seed, dataset version and preprocessing. Putting that beside the figure
 * rather than in a footnote is the point: a reader should not have to take the provenance on
 * trust, and a panel asking "how do we know this" gets the answer without leaving the screen.
 *
 * A run from a modified working tree is called out, not hidden. `-dirty` means the code that
 * produced the number is not the code the named commit holds, so the result cannot be
 * reproduced from it. That is a real limitation and it belongs on the face of the result.
 */

import type { RunProvenance } from "@shared/api/contracts";

import styles from "./RunProvenanceBlock.module.css";

export interface RunProvenanceBlockProps {
  readonly provenance: RunProvenance;
}

/** `20260730T115119Z` is what the filename carries; a reader wants a date. */
function readableTimestamp(compact: string): string {
  const match = /^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z$/.exec(compact);
  if (match === null) return compact;
  const [, year, month, day, hour, minute] = match;
  return `${year ?? ""}-${month ?? ""}-${day ?? ""} ${hour ?? ""}:${minute ?? ""} UTC`;
}

function readableDuration(seconds: number): string {
  if (seconds < 90) return `${seconds.toFixed(0)} seconds`;
  const minutes = seconds / 60;
  if (minutes < 90) return `${minutes.toFixed(0)} minutes`;
  return `${(minutes / 60).toFixed(1)} hours`;
}

export function RunProvenanceBlock({ provenance }: RunProvenanceBlockProps) {
  return (
    <div className={styles.block}>
      {provenance.reproducible ? null : (
        <p className={styles.dirty}>
          <span aria-hidden="true">▲</span>
          <span>
            This run came from a modified working tree — its commit ends <code>-dirty</code>. The
            numbers below are what the run produced, but checking out {provenance.commit.replace("-dirty", "")}{" "}
            will not reproduce them exactly. Re-run it from a clean tree before quoting it.
          </span>
        </p>
      )}

      <dl className={styles.grid}>
        <div>
          <dt>Run</dt>
          <dd>{readableTimestamp(provenance.startedUtc)}</dd>
        </div>
        <div>
          <dt>Took</dt>
          <dd>{readableDuration(provenance.durationSeconds)}</dd>
        </div>
        <div>
          <dt>Code</dt>
          <dd className={styles.mono}>{provenance.commit}</dd>
        </div>
        <div>
          <dt>Seed</dt>
          <dd className={styles.mono}>{provenance.seed}</dd>
        </div>
        <div>
          <dt>Dataset</dt>
          <dd>
            {provenance.dataset.name} &middot; {provenance.dataset.rows.toLocaleString()} rows
          </dd>
        </div>
        <div>
          <dt>Artifact</dt>
          <dd className={styles.mono}>{provenance.artifact}</dd>
        </div>
      </dl>

      <p className={styles.hashes}>
        <span>
          raw log sha256 <code>{provenance.dataset.problemLogSha256.slice(0, 12)}</code>
        </span>
        <span>
          reduced sha256 <code>{provenance.dataset.reducedParquetSha256.slice(0, 12)}</code>
        </span>
        <span>
          reduced by <code>{provenance.dataset.reducedByCommit.slice(0, 12)}</code>
        </span>
      </p>
    </div>
  );
}
