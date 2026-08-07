/**
 * Plain-language definitions, kept in one place and used everywhere.
 *
 * This system's vocabulary is technical — posterior, pooled parameters, discriminability — and
 * a teacher has no reason to know any of it. Leaving the terms unexplained makes a screen that
 * looks authoritative and cannot be acted on, which is worse than one that looks unfinished.
 *
 * Definitions live here rather than beside each use so the same term is never explained two
 * different ways in two places.
 */

import type { ReactNode } from "react";

import styles from "./Explain.module.css";

export const GLOSSARY = {
  posterior:
    "How likely the learner is to have mastered this, on a scale of 0 to 1, given everything they have answered so far.",
  threshold:
    "The posterior a learner must reach before the system treats a concept as mastered. Set to 0.95, the standard from the knowledge-tracing literature.",
  gap: "The earliest concept the learner has not mastered but is ready to learn — everything it depends on is already mastered. This is the thing to teach next.",
  prerequisite:
    "A concept that must be mastered before another can sensibly be taught.",
  fitted:
    "The estimate uses parameters learned from this concept's own attempt data, which is the stronger case.",
  pooled:
    "There was too little data to model this concept on its own, so an average across the whole graph was used. Treat the verdict as weaker.",
  weak: "The concept's parameters barely tell mastery apart from guessing, so no number of questions can settle it. Treat the verdict as a suggestion.",
  probe: "One question put to the learner at one concept.",
  discriminability:
    "How much one question is worth here: the gap between how often someone who knows this answers correctly and how often someone who does not. Near zero means the question tells you almost nothing.",
  unassessed:
    "Nothing is known about this learner at this concept — they have never been asked. Not the same as having failed it.",
  session: "One sitting, in which the learner was asked about one or more concepts.",
  area: "The broadest grouping the source dataset gives a concept.",
  topic: "The grouping within an area, as the source dataset labels it.",
  coverage:
    "The share of possible concept pairs the model actually gave a readable answer for. Below 100% means some pairs are still unanswered — they were skipped rather than guessed, so any figure describes what was asked, not the whole topic.",
  agreement:
    "How often the teacher accepted what the model suggested. With one teacher this is the whole result; it says nothing about whether two teachers would agree with each other.",
  kappa:
    "Agreement between two teachers, corrected for how often they would have agreed by chance. High raw agreement with low kappa means they both said the same thing to nearly everything, which confirms little.",
  auc: "The chance that a question the learner got right was given a higher predicted probability than one they got wrong. 0.50 means the model is no better than a coin flip; 1.00 would be perfect.",
} as const;

export type Term = keyof typeof GLOSSARY;

export interface ExplainProps {
  readonly term: Term;
  /** Overrides the term itself as the visible text. Any node, since callers wrap markup. */
  readonly children?: ReactNode;
}

/**
 * A term with its definition attached.
 *
 * The definition is in the accessible name as well as the tooltip, so it is available to a
 * screen reader and on keyboard focus rather than to a mouse alone. The accessible name is
 * built from the term rather than from the visible children, because children may be markup
 * and the term is always a plain word.
 */
export function Explain({ term, children }: ExplainProps) {
  const definition = GLOSSARY[term];
  return (
    <span
      className={styles.term}
      title={definition}
      tabIndex={0}
      role="note"
      aria-label={`${term}: ${definition}`}
    >
      {children ?? term}
      <span className={styles.marker} aria-hidden="true">
        ?
      </span>
    </span>
  );
}

/** A block of guidance at the top of a screen, answering "what am I looking at". */
export function Guidance({ children }: { readonly children: ReactNode }) {
  return <p className={styles.guidance}>{children}</p>;
}
