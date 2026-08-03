/**
 * The two agreement statistics, kept apart on screen as they are in the code.
 *
 * Model-expert agreement is how often the expert accepted what the model proposed; inter-rater
 * agreement is how often two experts agreed with each other. They answer different questions
 * and conflating them would be the easiest way to overstate the result, so they are separate
 * blocks with their own headings rather than a single row of figures.
 *
 * Raw agreement is shown beside kappa because kappa is a correction to it. The failure worth
 * seeing is high raw agreement with low kappa: the reviewer accepted nearly everything, so the
 * review confirmed little.
 */

import type { Agreement } from "@shared/api/contracts";

import styles from "./AgreementPanel.module.css";

export interface AgreementPanelProps {
  readonly agreement: Agreement | null;
}

function percent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

export function AgreementPanel({ agreement }: AgreementPanelProps) {
  if (agreement === null) {
    return <p className={styles.pending}>Agreement appears once something has been reviewed.</p>;
  }

  return (
    <div className={styles.panel}>
      <section aria-label="Model-expert agreement">
        <h3 className={styles.heading}>Model against expert</h3>
        {agreement.modelExpert.length === 0 ? (
          <p className={styles.pending}>Nothing reviewed yet.</p>
        ) : (
          agreement.modelExpert.map((result) => (
            <dl key={result.reviewer} className={styles.stats}>
              <div className={styles.reviewer}>
                <dt>Reviewer</dt>
                <dd>{result.reviewer}</dd>
              </div>
              <div>
                <dt>Accepted</dt>
                <dd className={styles.number}>
                  {percent(result.acceptanceRate)}
                  <span className={styles.detail}>
                    {result.accepted} of {result.reviewed}
                  </span>
                </dd>
              </div>
              <div>
                <dt title="Of the relations the expert agreed exist, how many the model reversed">
                  Wrong direction
                </dt>
                <dd className={styles.number}>
                  {percent(result.directionErrorRate)}
                  <span className={styles.detail}>{result.reversedCount} reversed</span>
                </dd>
              </div>
              <div>
                <dt>Rejected</dt>
                <dd className={styles.number}>{result.rejected}</dd>
              </div>
              <div>
                <dt title="How much of the candidate this reviewer has judged">Coverage</dt>
                <dd className={styles.number}>
                  {percent(result.coverage)}
                  <span className={styles.detail}>
                    {result.reviewed} of {result.proposed}
                  </span>
                </dd>
              </div>
            </dl>
          ))
        )}
      </section>

      <section aria-label="Inter-rater agreement">
        <h3 className={styles.heading}>Expert against expert</h3>
        {agreement.interRaterNote !== null ? (
          <p className={styles.note}>{agreement.interRaterNote}</p>
        ) : (
          agreement.interRater.map((result) => (
            <dl key={`${result.first}-${result.second}`} className={styles.stats}>
              <div className={styles.reviewer}>
                <dt>Pair</dt>
                <dd>
                  {result.first} &amp; {result.second}
                </dd>
              </div>
              <div>
                <dt>Raw agreement</dt>
                <dd className={styles.number}>
                  {percent(result.rawAgreement)}
                  <span className={styles.detail}>
                    {result.agreed} of {result.compared}
                  </span>
                </dd>
              </div>
              <div>
                <dt title="Agreement corrected for what two raters would reach by chance">
                  Cohen&rsquo;s kappa
                </dt>
                <dd className={styles.number}>{result.kappa.toFixed(3)}</dd>
              </div>
            </dl>
          ))
        )}
      </section>
    </div>
  );
}
