/**
 * How the learner's estimated mastery falls as the walk goes backwards.
 *
 * The job is change along an ordered sequence — the walk's own order — against a fixed
 * baseline, so this is a line with a reference rule at the mastery threshold. One series, so
 * no legend box: the title says what is plotted, and a single swatch would only restate it.
 *
 * Labels are selective by design. The gap is labelled because it is the answer; nothing else
 * carries a number, because a value on every point goes unread. The rest lives in the
 * crosshair tooltip and in the step table below the chart, so no value is gated behind hover.
 *
 * Status colour marks the two verdicts, and never alone: the shape of the marker changes with
 * it, the tooltip names the verdict in words, and the table repeats it.
 */

import { useId, useMemo, useState } from "react";

import type { TraceStep } from "@shared/api/contracts";
import { cx } from "@shared/lib/cx";

import styles from "./PosteriorChart.module.css";

export interface PosteriorChartProps {
  readonly steps: readonly TraceStep[];
  readonly threshold: number;
  readonly gapComponentId: string | null;
}

// A wide, shallow aspect now that the chart has the full column. The viewBox scales to the
// container, so this is a shape rather than a size: proportions that keep twenty points from
// crowding without the plot becoming a tall band of empty space.
const WIDTH = 1120;
const HEIGHT = 300;
const PAD = { top: 22, right: 132, bottom: 42, left: 52 };
const TICKS = [0, 0.25, 0.5, 0.75, 1];

/** Concept names run long; the chart labels one of them and must not run off the plot. */
function shorten(id: string): string {
  const words = id.replace(/_/g, " ");
  return words.length > 26 ? `${words.slice(0, 25)}…` : words;
}

export function PosteriorChart({ steps, threshold, gapComponentId }: PosteriorChartProps) {
  const clipId = useId();
  const [hovered, setHovered] = useState<number | null>(null);

  const plotWidth = WIDTH - PAD.left - PAD.right;
  const plotHeight = HEIGHT - PAD.top - PAD.bottom;

  const points = useMemo(
    () =>
      steps.map((step, index) => ({
        step,
        index,
        x:
          PAD.left +
          (steps.length <= 1 ? plotWidth / 2 : (index / (steps.length - 1)) * plotWidth),
        y: PAD.top + (1 - step.posterior) * plotHeight,
      })),
    [steps, plotWidth, plotHeight],
  );

  if (points.length === 0) {
    return <p className={styles.empty}>No steps to plot.</p>;
  }

  const path = points
    .map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(2)} ${p.y.toFixed(2)}`)
    .join(" ");
  const thresholdY = PAD.top + (1 - threshold) * plotHeight;
  const active = hovered === null ? null : points[hovered];

  return (
    <figure className={styles.figure}>
      <svg
        viewBox={`0 0 ${WIDTH.toString()} ${HEIGHT.toString()}`}
        className={styles.svg}
        role="img"
        aria-label={`Posterior mastery across ${String(steps.length)} visited components, against a threshold of ${threshold.toFixed(2)}`}
        onMouseLeave={() => {
          setHovered(null);
        }}
      >
        <defs>
          <clipPath id={clipId}>
            <rect x={PAD.left} y={PAD.top} width={plotWidth} height={plotHeight} />
          </clipPath>
        </defs>

        {/* Hairline grid, one step off surface, recessive. */}
        {TICKS.map((tick) => {
          const y = PAD.top + (1 - tick) * plotHeight;
          return (
            <g key={tick}>
              <line
                x1={PAD.left}
                x2={WIDTH - PAD.right}
                y1={y}
                y2={y}
                className={styles.grid}
              />
              <text x={PAD.left - 10} y={y + 4} className={styles.tick} textAnchor="end">
                {(tick * 100).toFixed(0)}%
              </text>
            </g>
          );
        })}

        <line
          x1={PAD.left}
          x2={PAD.left}
          y1={PAD.top}
          y2={PAD.top + plotHeight}
          className={styles.axis}
        />

        {/* The baseline the whole diagnosis is decided against. */}
        <line
          x1={PAD.left}
          x2={WIDTH - PAD.right}
          y1={thresholdY}
          y2={thresholdY}
          className={styles.threshold}
        />
        {/* Labelled in the right margin rather than over the plot, so it never collides with
            the line, and in words rather than only a number. */}
        <text x={WIDTH - PAD.right + 10} y={thresholdY - 4} className={styles.thresholdLabel}>
          counts as learned
        </text>
        <text x={WIDTH - PAD.right + 10} y={thresholdY + 12} className={styles.thresholdSub}>
          above {(threshold * 100).toFixed(0)}%
        </text>

        <path d={path} className={styles.line} clipPath={`url(#${clipId})`} />

        {points.map((point) => {
          const isGap = point.step.componentId === gapComponentId;
          const mastered = point.step.mastered;
          return (
            <g key={`${point.step.componentId}-${String(point.index)}`}>
              {/* Hit target larger than the mark, per the interaction spec. */}
              <circle
                cx={point.x}
                cy={point.y}
                r={14}
                fill="transparent"
                onMouseEnter={() => {
                  setHovered(point.index);
                }}
              />
              <circle
                cx={point.x}
                cy={point.y}
                r={isGap ? 6.5 : 4.5}
                className={
                  isGap ? styles.gapMarker : mastered ? styles.masteredMarker : styles.failedMarker
                }
              />
            </g>
          );
        })}

        {active !== null && active !== undefined ? (
          <line
            x1={active.x}
            x2={active.x}
            y1={PAD.top}
            y2={PAD.top + plotHeight}
            className={styles.crosshair}
          />
        ) : null}

        {/* The one direct label the chart carries. Named rather than "gap", because the
            concept is the answer and a reader should not have to cross-reference. */}
        {gapComponentId !== null
          ? points
              .filter((p) => p.step.componentId === gapComponentId)
              .map((p) => (
                <text
                  key="gap-label"
                  x={p.x}
                  y={p.y - 16}
                  className={styles.gapLabel}
                  textAnchor={p.x > WIDTH - PAD.right - 180 ? "end" : "start"}
                >
                  teach this: {shorten(gapComponentId)}
                </text>
              ))
          : null}

        <text x={PAD.left} y={HEIGHT - 10} className={styles.axisLabel} textAnchor="start">
          checked first
        </text>
        <text
          x={WIDTH - PAD.right}
          y={HEIGHT - 10}
          className={styles.axisLabel}
          textAnchor="end"
        >
          checked last, furthest back
        </text>
      </svg>

      {/* One series, so no legend box for the line — the card title names it. The markers
          carry status, though, and status never travels as colour alone: this key gives each
          one a word, and the step table below repeats every value. */}
      <ul className={styles.key}>
        <li>
          <span className={cx(styles.keyDot, styles.keyMastered)} aria-hidden="true" />
          mastered
        </li>
        <li>
          <span className={cx(styles.keyDot, styles.keyFailed)} aria-hidden="true" />
          not mastered
        </li>
        <li>
          <span className={cx(styles.keyDot, styles.keyGap)} aria-hidden="true" />
          the gap
        </li>
      </ul>

      {active !== null && active !== undefined ? (
        <div
          className={cx(
            styles.tooltip,
            // Anchored away from whichever edge it is near, so it never runs outside the
            // card. Without this the first and last points push it off the side, and a point
            // near the top pushes it above the chart.
            active.x > WIDTH * 0.66 && styles.tooltipRight,
            active.x < WIDTH * 0.33 && styles.tooltipLeft,
            active.y < HEIGHT * 0.35 && styles.tooltipBelow,
          )}
          style={{
            left: `${((active.x / WIDTH) * 100).toFixed(2)}%`,
            top: `${((active.y / HEIGHT) * 100).toFixed(2)}%`,
          }}
        >
          <p className={styles.tooltipName}>{active.step.componentId}</p>
          <p className={styles.tooltipRow}>
            posterior <strong className="tabular">{active.step.posterior.toFixed(4)}</strong>
          </p>
          <p className={styles.tooltipRow}>
            {active.step.mastered ? "mastered" : "not mastered"} &middot; {active.step.evidence}
          </p>
          {active.step.weak ? (
            <p className={styles.tooltipWeak}>
              evidence too weak to settle this (d ={" "}
              {active.step.discriminability.toFixed(2)})
            </p>
          ) : null}
        </div>
      ) : null}
    </figure>
  );
}
