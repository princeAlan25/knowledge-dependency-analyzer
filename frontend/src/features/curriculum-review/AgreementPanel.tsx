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
import { Explain } from "@shared/ui/Explain";

import styles from "./AgreementPanel.module.css";

export interface AgreementPanelProps {
  readonly agreement: Agreement | null;
}

function percent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

/**
 * Landis and Koch's conventional bands, in words.
 *
 * A bare kappa means nothing to a reader who has not met one, and the number alone invites
 * treating 0.4 and 0.8 as similar. The words are the standard reading, not an interpretation
 * invented here.
 */
function kappaWords(kappa: number): string {
  if (kappa >= 0.81) return "almost perfect";
  if (kappa >= 0.61) return "substantial";
  if (kappa >= 0.41) return "moderate";
  if (kappa >= 0.21) return "fair";
  if (kappa > 0) return "slight";
  return "no better than chance";
}

export function AgreementPanel({ agreement }: AgreementPanelProps) {
  if (agreement === null) {
    return <p className={styles.pending}>Agreement appears once something has been reviewed.</p>;
  }

  return (
    <div className={styles.panel}>
      <section aria-label="How often the teacher agreed with the computer">
        <h3 className={styles.heading}>You against the computer</h3>
        {agreement.modelExpert.length === 0 ? (
          <p className={styles.pending}>Answer a few and this fills in.</p>
        ) : (
          agreement.modelExpert.map((result) => (
            <dl key={result.reviewer} className={styles.stats}>
              <div className={styles.reviewer}>
                <dt>Teacher</dt>
                <dd>{result.reviewer}</dd>
              </div>
              <div>
                <dt>You agreed with it</dt>
                <dd className={styles.number}>
                  {percent(result.acceptanceRate)}
                  <span className={styles.detail}>
                    {result.accepted} of the {result.reviewed} you answered
                  </span>
                </dd>
              </div>
              <div>
                <dt>Right pair, wrong way round</dt>
                <dd className={styles.number}>
                  {percent(result.directionErrorRate)}
                  <span className={styles.detail}>{result.reversedCount} you reversed</span>
                </dd>
              </div>
              <div>
                <dt>Not related at all</dt>
                <dd className={styles.number}>{result.rejected}</dd>
              </div>
              <div>
                <dt>
                  <Explain term="coverage">How much you have got through</Explain>
                </dt>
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

      <section aria-label="How often two teachers agreed with each other">
        <h3 className={styles.heading}>Teacher against teacher</h3>
        {agreement.interRaterNote !== null ? (
          <p className={styles.note}>{agreement.interRaterNote}</p>
        ) : (
          agreement.interRater.map((result) => (
            <dl key={`${result.first}-${result.second}`} className={styles.stats}>
              <div className={styles.reviewer}>
                <dt>Compared</dt>
                <dd>
                  {result.first} &amp; {result.second}
                </dd>
              </div>
              <div>
                <dt>Said the same thing</dt>
                <dd className={styles.number}>
                  {percent(result.rawAgreement)}
                  <span className={styles.detail}>
                    {result.agreed} of {result.compared} both answered
                  </span>
                </dd>
              </div>
              <div>
                <dt>
                  <Explain term="kappa">Allowing for lucky guesses</Explain>
                </dt>
                <dd className={styles.number}>
                  {result.kappa.toFixed(2)}
                  <span className={styles.detail}>{kappaWords(result.kappa)}</span>
                </dd>
              </div>
            </dl>
          ))
        )}
      </section>
    </div>
  );
}
