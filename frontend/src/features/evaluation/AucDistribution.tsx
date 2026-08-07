/**
 * How the 527 per-component AUCs are spread, not just where their average sits.
 *
 * The headline figure is a single number over hundreds of separate fits, and a single number
 * hides the thing a panel will ask about: how many components the model barely separates at
 * all. A histogram answers that directly — the bar at 0.50–0.55 is components performing at
 * chance, and it is visible rather than averaged away.
 *
 * Magnitude by category, so bars; one series, so no legend. Binning happens here rather than
 * on the server so the width stays a presentation choice, and the count in every bar is a
 * count of rows in the artifact, never an estimate.
 */

import { useMemo, useState } from "react";

import type { ComponentAccuracy } from "@shared/api/contracts";

import styles from "./AucDistribution.module.css";

export interface AucDistributionProps {
  readonly components: readonly ComponentAccuracy[];
  /** Drawn as a reference rule, because it is the number quoted above the chart. */
  readonly headline: number;
}

const WIDTH = 720;
const HEIGHT = 260;
const PAD = { top: 18, right: 16, bottom: 46, left: 46 };
const BIN_WIDTH = 0.05;
const FLOOR = 0.5;
const CEILING = 1;

interface Bin {
  readonly from: number;
  readonly to: number;
  readonly count: number;
}

function bin(components: readonly ComponentAccuracy[]): Bin[] {
  // Counted off an integer index rather than by accumulating the width, so boundaries land on
  // 0.55 and 0.60 exactly instead of drifting to 0.6000000000000001 over ten additions.
  const count = Math.round((CEILING - FLOOR) / BIN_WIDTH);
  return Array.from({ length: count }, (_, index) => {
    const from = FLOOR + index * BIN_WIDTH;
    const to = FLOOR + (index + 1) * BIN_WIDTH;
    // The last bin closes on 1.0; every other is half-open, so nothing is counted twice.
    const isLast = index === count - 1;
    return {
      from,
      to,
      count: components.filter((c) => c.auc >= from && (isLast ? c.auc <= to : c.auc < to)).length,
    };
  });
}

export function AucDistribution({ components, headline }: AucDistributionProps) {
  const [hovered, setHovered] = useState<number | null>(null);
  const bins = useMemo(() => bin(components), [components]);

  const belowFloor = components.filter((c) => c.auc < FLOOR).length;
  const tallest = Math.max(1, ...bins.map((b) => b.count));
  const plotWidth = WIDTH - PAD.left - PAD.right;
  const plotHeight = HEIGHT - PAD.top - PAD.bottom;
  // A 2px surface gap between adjacent bars, per the mark spec.
  const barWidth = plotWidth / bins.length - 2;

  const x = (index: number): number => PAD.left + (index / bins.length) * plotWidth;
  const y = (count: number): number => PAD.top + (1 - count / tallest) * plotHeight;
  const headlineX = PAD.left + ((headline - FLOOR) / (CEILING - FLOOR)) * plotWidth;
  const active = hovered === null ? null : bins[hovered];

  return (
    <figure className={styles.figure}>
      <svg
        viewBox={`0 0 ${WIDTH.toString()} ${HEIGHT.toString()}`}
        className={styles.svg}
        role="img"
        aria-label={`Distribution of held-out AUC across ${components.length.toString()} knowledge components`}
        onMouseLeave={() => {
          setHovered(null);
        }}
      >
        {[0, 0.5, 1].map((fraction) => {
          const count = Math.round(tallest * fraction);
          return (
            <g key={fraction}>
              <line
                x1={PAD.left}
                x2={WIDTH - PAD.right}
                y1={y(count)}
                y2={y(count)}
                className={styles.gridline}
              />
              <text x={PAD.left - 8} y={y(count) + 3.5} className={styles.tick} textAnchor="end">
                {count}
              </text>
            </g>
          );
        })}

        {bins.map((entry, index) => (
          <g key={entry.from}>
            <rect
              x={x(index)}
              y={PAD.top}
              width={barWidth + 2}
              height={plotHeight}
              fill="transparent"
              onMouseEnter={() => {
                setHovered(index);
              }}
            />
            <rect
              x={x(index)}
              y={y(entry.count)}
              width={barWidth}
              height={Math.max(0, PAD.top + plotHeight - y(entry.count))}
              rx={4}
              className={styles.bar}
            />
          </g>
        ))}

        <line
          x1={PAD.left}
          x2={WIDTH - PAD.right}
          y1={PAD.top + plotHeight}
          y2={PAD.top + plotHeight}
          className={styles.axis}
        />

        {/* The quoted figure, placed against the spread it summarises. */}
        <line
          x1={headlineX}
          x2={headlineX}
          y1={PAD.top}
          y2={PAD.top + plotHeight}
          className={styles.headline}
        />
        {/* Flipped to the left of its rule once the rule sits in the right third, so the label
            never runs past the edge of the plot on a high-scoring run. */}
        <text
          x={headlineX + (headlineX > PAD.left + plotWidth * 0.66 ? -6 : 6)}
          y={PAD.top + 11}
          className={styles.headlineLabel}
          textAnchor={headlineX > PAD.left + plotWidth * 0.66 ? "end" : "start"}
        >
          the figure quoted: {headline.toFixed(3)}
        </text>

        {[0.5, 0.6, 0.7, 0.8, 0.9, 1].map((value) => (
          <text
            key={value}
            x={PAD.left + ((value - FLOOR) / (CEILING - FLOOR)) * plotWidth}
            y={HEIGHT - 26}
            className={styles.tick}
            textAnchor="middle"
          >
            {value.toFixed(2)}
          </text>
        ))}

        <text x={PAD.left} y={HEIGHT - 8} className={styles.axisLabel} textAnchor="start">
          0.50 is a coin flip
        </text>
        <text x={WIDTH - PAD.right} y={HEIGHT - 8} className={styles.axisLabel} textAnchor="end">
          1.00 would be perfect
        </text>
      </svg>

      {active !== undefined && active !== null ? (
        <div className={styles.tooltip}>
          <p className={styles.tooltipRow}>
            <strong className="tabular">{active.count}</strong> of{" "}
            <strong className="tabular">{components.length}</strong> concepts score{" "}
            {active.from.toFixed(2)} to {active.to.toFixed(2)}
          </p>
        </div>
      ) : null}

      <p className={styles.note}>
        {belowFloor === 0
          ? "No concept scored below 0.50, so no fit does worse than guessing."
          : `${belowFloor.toString()} concepts scored below 0.50 and fall outside this axis.`}
      </p>
    </figure>
  );
}
