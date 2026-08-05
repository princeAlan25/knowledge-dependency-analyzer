/**
 * A learner's history, nested the way the dataset classifies its own components.
 *
 * Area contains topics, topics contain components, and a component contains every observation
 * of it in the order it happened. Nothing here invents a level: a component the dataset never
 * classified appears under an explicit "unclassified" heading, which is the honest answer and
 * also the one that prompts someone to go and fix the source data.
 *
 * Areas and topics start open because the point of the screen is the shape of the whole
 * history; individual components start closed because a learner with fifty of them would
 * otherwise open to a wall of numbers.
 */

import { useState } from "react";

import type { AreaHistory, ComponentHistory } from "@shared/api/contracts";
import { Badge } from "@shared/ui/Badge";

import styles from "./JourneyTree.module.css";

export interface JourneyTreeProps {
  readonly areas: readonly AreaHistory[];
}

function when(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function Movement({ from, to }: { readonly from: number; readonly to: number }) {
  const delta = to - from;
  // A direction word beside the arrow, so the meaning does not rest on the glyph alone.
  const direction = delta > 0.0005 ? "rose" : delta < -0.0005 ? "fell" : "unchanged";
  return (
    <span className={styles.movement}>
      <span className="tabular">{from.toFixed(3)}</span>
      <span aria-hidden="true"> → </span>
      <span className="tabular">{to.toFixed(3)}</span>
      <span className={styles.direction}> {direction}</span>
    </span>
  );
}

function Component({ history }: { readonly history: ComponentHistory }) {
  const [open, setOpen] = useState(false);

  return (
    <li className={styles.component}>
      <button
        type="button"
        className={styles.componentHeader}
        onClick={() => {
          setOpen(!open);
        }}
        aria-expanded={open}
      >
        <span className={styles.chevron} aria-hidden="true">
          {open ? "▾" : "▸"}
        </span>
        <code className={styles.componentName}>{history.componentId}</code>
        <span className={styles.componentMeta}>
          {history.sessions} session{history.sessions === 1 ? "" : "s"} ·{" "}
          {history.totalProbes} probe{history.totalProbes === 1 ? "" : "s"}
        </span>
        <Badge tone={history.mastered ? "good" : "critical"}>
          {history.mastered ? "mastered" : "not mastered"}
        </Badge>
      </button>

      {open ? (
        <ol className={styles.assessments}>
          {history.assessments.map((assessment, index) => (
            <li key={`${assessment.sessionId}-${index.toString()}`}>
              <span className={styles.stamp}>{when(assessment.observedAt)}</span>
              <Movement from={assessment.prior} to={assessment.posterior} />
              <span className={styles.detail}>
                {assessment.probesServed} probe
                {assessment.probesServed === 1 ? "" : "s"} · {assessment.evidence}
              </span>
            </li>
          ))}
        </ol>
      ) : null}
    </li>
  );
}

export function JourneyTree({ areas }: JourneyTreeProps) {
  if (areas.length === 0) {
    return (
      <p className={styles.empty}>
        No assessments recorded for this learner yet. A history begins at their first
        diagnostic session.
      </p>
    );
  }

  return (
    <div className={styles.tree}>
      {areas.map((area) => (
        <section key={area.area} className={styles.area}>
          <header className={styles.areaHeader}>
            <h3 className={styles.areaName}>{area.area}</h3>
            <span className={styles.count}>
              {area.mastered} of {area.assessed} mastered
            </span>
          </header>

          {area.topics.map((topic) => (
            <div key={topic.topic} className={styles.topic}>
              <header className={styles.topicHeader}>
                <h4 className={styles.topicName}>{topic.topic}</h4>
                <span className={styles.count}>
                  {topic.mastered} of {topic.assessed}
                </span>
              </header>
              <ul className={styles.components}>
                {topic.components.map((component) => (
                  <Component key={component.componentId} history={component} />
                ))}
              </ul>
            </div>
          ))}
        </section>
      ))}
    </div>
  );
}
