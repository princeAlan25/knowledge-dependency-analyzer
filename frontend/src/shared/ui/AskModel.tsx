/**
 * An optional paragraph, written by a language model, about figures this system computed.
 *
 * Four rules hold everywhere this appears, and they are the reason it is one component rather
 * than six hand-rolled panels:
 *
 * It never replaces anything. The deterministic explanation is already on the screen and stays
 * there; this sits underneath it.
 *
 * It is asked for. Nothing is fetched until someone presses the button, so a defence never
 * waits on a network call and a gateway that is not running costs nothing until it is wanted.
 *
 * It is labelled. The model that wrote it is named on the answer. An unattributed sentence
 * beside a measured figure reads as though the system asserted it, and that is the one
 * confusion this project cannot afford.
 *
 * It fails quietly. An unreachable gateway leaves a short note saying the figures above are
 * unaffected, because they are: they were computed here, not there.
 */

import { useState } from "react";

import { ApiError, fetchExplanation } from "@shared/api/client";
import type { Explanation, ExplanationTopic } from "@shared/api/contracts";

import styles from "./AskModel.module.css";

export interface AskModelProps {
  readonly topic: ExplanationTopic;
  /** Figures already computed here. Sent to the model as settled fact. */
  readonly facts: Readonly<Record<string, string>>;
  readonly label?: string;
}

export function AskModel({ topic, facts, label = "Explain this in plain words" }: AskModelProps) {
  const [explanation, setExplanation] = useState<Explanation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function ask() {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      setExplanation(await fetchExplanation(topic, facts));
    } catch (cause: unknown) {
      setError(
        cause instanceof ApiError
          ? cause.message
          : "The model could not be reached. The figures above are unaffected — they are worked out here, not by a model.",
      );
      setExplanation(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.ask}>
      <button className={styles.button} type="button" disabled={busy} onClick={() => void ask()}>
        {busy ? "Asking…" : explanation === null ? label : "Ask again"}
      </button>

      {explanation !== null ? (
        <figure className={styles.answer}>
          <p className={styles.text}>{explanation.text}</p>
          <figcaption className={styles.attribution}>
            Written by {explanation.model}, not measured. The figures above are computed by this
            system.
          </figcaption>
        </figure>
      ) : null}

      {error !== null ? (
        <p className={styles.unavailable} role="status">
          {error}
        </p>
      ) : null}
    </div>
  );
}
