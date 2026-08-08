/**
 * How one learner's estimated mastery has moved, session by session.
 *
 * Change over an ordered sequence, so a line. Two levels are drawn at once: a faint line per
 * concept, and the bold mean across everything assessed in each session. The faint lines are
 * what stop the mean from lying — a mean that holds steady while one concept climbs and another
 * falls looks like nothing happening.
 *
 * The 95% rule is the decision line, not data, so it is dashed and wears ink rather than the
 * series colour. It is the only reference here: there is no cohort line, because with a handful
 * of registered learners a "typical learner" curve would be a drawn average of almost nobody.
 *
 * One session is not a trend and the chart says so rather than drawing a line through a single
 * point.
 */

import { useId, useMemo, useState } from "react";

import type { LearnerJourney } from "@shared/api/contracts";
import { cx } from "@shared/lib/cx";

import styles from "./MasteryTrend.module.css";

export interface MasteryTrendProps {
  readonly journey: LearnerJourney;
  readonly threshold: number;
}

const WIDTH = 720;
const HEIGHT = 260;
const PAD = { top: 20, right: 116, bottom: 40, left: 46 };
const TICKS = [0, 0.25, 0.5, 0.75, 1];

interface Point {
  readonly sessionId: string;
  readonly posterior: number;
}

interface Series {
  readonly componentId: string;
  readonly points: readonly Point[];
}

function readable(componentId: string): string {
  return componentId.replace(/_/g, " ");
}

export function MasteryTrend({ journey, threshold }: MasteryTrendProps) {
  const clipId = useId();
  const [hovered, setHovered] = useState<number | null>(null);

  const order = useMemo(
    () => journey.sessions.map((session) => session.sessionId),
    [journey.sessions],
  );

  const series = useMemo<readonly Series[]>(() => {
    const collected: Series[] = [];
    for (const area of journey.areas) {
      for (const topic of area.topics) {
        for (const component of topic.components) {
          collected.push({
            componentId: component.componentId,
            points: component.assessments.map((assessment) => ({
              sessionId: assessment.sessionId,
              posterior: assessment.posterior,
            })),
          });
        }
      }
    }
    return collected;
  }, [journey.areas]);

  const means = useMemo(
    () =>
      order.map((sessionId) => {
        const values = series
          .flatMap((entry) => entry.points.filter((point) => point.sessionId === sessionId))
          .map((point) => point.posterior);
        return values.length === 0
          ? null
          : values.reduce((sum, value) => sum + value, 0) / values.length;
      }),
    [order, series],
  );

  if (order.length === 0) {
    return (
      <p className={styles.empty}>
        No sessions recorded yet. Record some answers and the movement appears here.
      </p>
    );
  }

  const plotWidth = WIDTH - PAD.left - PAD.right;
  const plotHeight = HEIGHT - PAD.top - PAD.bottom;
  const x = (index: number): number =>
    PAD.left + (order.length <= 1 ? plotWidth / 2 : (index / (order.length - 1)) * plotWidth);
  const y = (value: number): number => PAD.top + (1 - value) * plotHeight;
  const thresholdY = y(threshold);

  const path = (points: readonly (number | null)[]): string =>
    points
      .map((value, index) =>
        value === null ? "" : `${index === 0 ? "M" : "L"}${x(index).toFixed(1)} ${y(value).toFixed(1)}`,
      )
      .filter((segment) => segment !== "")
      .join(" ")
      .replace(/^L/, "M");

  const active = hovered === null ? null : means[hovered];

  return (
    <figure className={styles.figure}>
      <svg
        viewBox={`0 0 ${WIDTH.toString()} ${HEIGHT.toString()}`}
        className={styles.svg}
        role="img"
        aria-label={`Estimated mastery across ${order.length.toString()} session${order.length === 1 ? "" : "s"}, against a threshold of ${(threshold * 100).toFixed(0)} per cent`}
        onMouseLeave={() => {
          setHovered(null);
        }}
      >
        <defs>
          <clipPath id={clipId}>
            <rect x={PAD.left} y={PAD.top} width={plotWidth} height={plotHeight} />
          </clipPath>
        </defs>

        {TICKS.map((tick) => (
          <g key={tick}>
            <line x1={PAD.left} x2={WIDTH - PAD.right} y1={y(tick)} y2={y(tick)} className={styles.gridline} />
            <text x={PAD.left - 9} y={y(tick) + 4} className={styles.tick} textAnchor="end">
              {(tick * 100).toFixed(0)}%
            </text>
          </g>
        ))}

        <line
          x1={PAD.left}
          x2={WIDTH - PAD.right}
          y1={thresholdY}
          y2={thresholdY}
          className={styles.threshold}
        />
        <text x={WIDTH - PAD.right + 9} y={thresholdY - 4} className={styles.thresholdLabel}>
          counts as learned
        </text>
        <text x={WIDTH - PAD.right + 9} y={thresholdY + 12} className={styles.thresholdSub}>
          above {(threshold * 100).toFixed(0)}%
        </text>

        {/* Each concept, faintly. The mean alone would hide one climbing while another falls. */}
        {series.map((entry) => {
          const byIndex = order.map((sessionId) => {
            const point = entry.points.find((candidate) => candidate.sessionId === sessionId);
            return point === undefined ? null : point.posterior;
          });
          return (
            <path
              key={entry.componentId}
              d={path(byIndex)}
              className={styles.concept}
              clipPath={`url(#${clipId})`}
            />
          );
        })}

        <path d={path(means)} className={styles.mean} clipPath={`url(#${clipId})`} />

        {means.map((value, index) =>
          value === null ? null : (
            <g key={order[index] ?? index}>
              <circle cx={x(index)} cy={y(value)} r={14} fill="transparent" onMouseEnter={() => { setHovered(index); }} />
              <circle cx={x(index)} cy={y(value)} r={5} className={styles.meanMarker} />
            </g>
          ),
        )}

        <text x={PAD.left} y={HEIGHT - 10} className={styles.axisLabel} textAnchor="start">
          first session
        </text>
        {order.length > 1 ? (
          <text x={WIDTH - PAD.right} y={HEIGHT - 10} className={styles.axisLabel} textAnchor="end">
            most recent
          </text>
        ) : null}
      </svg>

      <div className={styles.key}>
        <span className={styles.keyItem}>
          <span className={cx(styles.keyLine, styles.keyMean)} aria-hidden="true" /> average across
          concepts
        </span>
        <span className={styles.keyItem}>
          <span className={cx(styles.keyLine, styles.keyConcept)} aria-hidden="true" /> one concept
        </span>
      </div>

      {order.length === 1 ? (
        <p className={styles.note}>
          One session so far, so there is nothing to compare it with yet. A second session gives
          this a direction.
        </p>
      ) : null}

      {active !== null && active !== undefined && hovered !== null ? (
        <div
          className={styles.tooltip}
          style={{ left: `${((x(hovered) / WIDTH) * 100).toFixed(1)}%` }}
        >
          <p className={styles.tooltipHead}>Session {hovered + 1}</p>
          <p className={styles.tooltipRow}>
            average <strong className="tabular">{(active * 100).toFixed(0)}%</strong>
          </p>
          <p className={styles.tooltipRow}>
            {series.filter((entry) =>
              entry.points.some((point) => point.sessionId === order[hovered]),
            ).length}{" "}
            concept(s) assessed
          </p>
        </div>
      ) : null}

      <p className={styles.legendNote}>
        {series.length === 1
          ? `Following ${readable(series[0]?.componentId ?? "")}.`
          : `Following ${series.length.toString()} concepts.`}
      </p>
    </figure>
  );
}
