/**
 * How often the tracer names exactly the right gap, as it is allowed more probes.
 *
 * Small multiples rather than five lines in one plot. The threshold sweep has five series, and
 * the emphasis form — one coloured, the rest grey — fails here: four grey lines cannot be told
 * apart, so identity would rest on nothing. One panel per threshold gives every panel a single
 * series, which needs no legend at all: the panel title names it, and the shared y-scale is
 * what makes the panels comparable.
 *
 * The Wilson interval is drawn as a band, not decoration. At 200 simulated learners a rate of
 * 1% rests on two successes, and a line without its interval invites reading a difference
 * between 1% and 2% that the data does not support.
 */

import { useId, useState } from "react";

import type { ThresholdSweep } from "@shared/api/contracts";

import styles from "./BudgetCurves.module.css";

export interface BudgetCurvesProps {
  readonly sweeps: readonly ThresholdSweep[];
  readonly referenceThreshold: number;
}

const WIDTH = 300;
const HEIGHT = 200;
const PAD = { top: 16, right: 18, bottom: 34, left: 42 };

/**
 * Shared across panels so their heights mean the same thing.
 *
 * Rounded up to a multiple of two percentage points, which keeps the midpoint gridline on a
 * whole percent. At a finer step the middle tick renders as a rounded value that does not sit
 * where the label says it does.
 */
function ceilingOf(sweeps: readonly ThresholdSweep[]): number {
  const highest = Math.max(
    0.04,
    ...sweeps.flatMap((sweep) => sweep.perBudget.map((point) => point.exactRateHigh)),
  );
  return Math.ceil(highest * 50) / 50;
}

export function BudgetCurves({ sweeps, referenceThreshold }: BudgetCurvesProps) {
  const ceiling = ceilingOf(sweeps);

  if (sweeps.length === 0) {
    return <p className={styles.empty}>This run recorded no thresholds.</p>;
  }

  return (
    <div className={styles.grid}>
      {sweeps.map((sweep) => (
        <BudgetPanel
          key={sweep.threshold}
          sweep={sweep}
          ceiling={ceiling}
          isReference={sweep.threshold === referenceThreshold}
        />
      ))}
    </div>
  );
}

interface BudgetPanelProps {
  readonly sweep: ThresholdSweep;
  readonly ceiling: number;
  readonly isReference: boolean;
}

function BudgetPanel({ sweep, ceiling, isReference }: BudgetPanelProps) {
  const clipId = useId();
  const [hovered, setHovered] = useState<number | null>(null);

  const plotWidth = WIDTH - PAD.left - PAD.right;
  const plotHeight = HEIGHT - PAD.top - PAD.bottom;
  const points = sweep.perBudget;

  // Budgets step 20, 80, 160, 320 — even spacing, because the question is "does more help",
  // not "how much per probe". A linear axis would crush the low end where the change happens.
  const x = (index: number): number =>
    PAD.left + (points.length <= 1 ? plotWidth / 2 : (index / (points.length - 1)) * plotWidth);
  const y = (rate: number): number => PAD.top + (1 - rate / ceiling) * plotHeight;

  if (points.length === 0) {
    return <p className={styles.empty}>No budgets recorded at this threshold.</p>;
  }

  const line = points
    .map((point, index) => `${index === 0 ? "M" : "L"}${x(index).toFixed(1)} ${y(point.exactRate).toFixed(1)}`)
    .join(" ");

  const band = [
    ...points.map((point, index) => `${index === 0 ? "M" : "L"}${x(index).toFixed(1)} ${y(point.exactRateHigh).toFixed(1)}`),
    ...points
      .slice()
      .reverse()
      .map((point, reverseIndex) => {
        const index = points.length - 1 - reverseIndex;
        return `L${x(index).toFixed(1)} ${y(point.exactRateLow).toFixed(1)}`;
      }),
    "Z",
  ].join(" ");

  const ticks = [0, ceiling / 2, ceiling];
  const active = hovered === null ? null : points[hovered];
  const last = points[points.length - 1];

  return (
    <figure className={styles.panel}>
      <figcaption className={styles.caption}>
        <span className={styles.captionTitle}>
          counts as learned above {(sweep.threshold * 100).toFixed(0)}%
        </span>
        {isReference ? <span className={styles.reference}>the setting the system ships</span> : null}
      </figcaption>

      <svg
        viewBox={`0 0 ${WIDTH.toString()} ${HEIGHT.toString()}`}
        className={styles.svg}
        role="img"
        aria-label={`Exact-gap rate against probe budget at a mastery threshold of ${sweep.threshold.toFixed(2)}`}
        onMouseLeave={() => {
          setHovered(null);
        }}
      >
        <defs>
          <clipPath id={clipId}>
            <rect x={PAD.left} y={PAD.top} width={plotWidth} height={plotHeight} />
          </clipPath>
        </defs>

        {ticks.map((tick) => (
          <g key={tick}>
            <line
              x1={PAD.left}
              x2={WIDTH - PAD.right}
              y1={y(tick)}
              y2={y(tick)}
              className={styles.gridline}
            />
            <text x={PAD.left - 8} y={y(tick) + 3.5} className={styles.tick} textAnchor="end">
              {(tick * 100).toFixed(0)}%
            </text>
          </g>
        ))}

        <path d={band} className={styles.band} clipPath={`url(#${clipId})`} />
        <path d={line} className={styles.line} clipPath={`url(#${clipId})`} />

        {points.map((point, index) => (
          <g key={point.budget}>
            <circle cx={x(index)} cy={y(point.exactRate)} r={12} fill="transparent" onMouseEnter={() => { setHovered(index); }} />
            <circle cx={x(index)} cy={y(point.exactRate)} r={4} className={styles.marker} />
            <text x={x(index)} y={HEIGHT - 16} className={styles.tick} textAnchor="middle">
              {point.budget}
            </text>
          </g>
        ))}

        {/* One direct label: the end of the line, which is the number a reader takes away. */}
        {last !== undefined ? (
          <text
            x={x(points.length - 1)}
            y={y(last.exactRate) - 10}
            className={styles.endLabel}
            textAnchor="end"
          >
            {(last.exactRate * 100).toFixed(1)}%
          </text>
        ) : null}

        <text x={WIDTH - PAD.right} y={HEIGHT - 2} className={styles.axisLabel} textAnchor="end">
          probes allowed
        </text>
      </svg>

      {active !== undefined && active !== null ? (
        <div className={styles.tooltip}>
          <p className={styles.tooltipRow}>
            <strong className="tabular">{active.budget}</strong> probes allowed
          </p>
          <p className={styles.tooltipRow}>
            exactly right in <strong className="tabular">{active.exact}</strong> of{" "}
            <strong className="tabular">{active.trials}</strong> ={" "}
            <strong className="tabular">{(active.exactRate * 100).toFixed(1)}%</strong>
          </p>
          <p className={styles.tooltipMuted}>
            could plausibly be {(active.exactRateLow * 100).toFixed(1)}% to{" "}
            {(active.exactRateHigh * 100).toFixed(1)}%
          </p>
          <p className={styles.tooltipMuted}>
            used {active.meanProbes.toFixed(1)} probes on average; ran out in{" "}
            {active.budgetExhausted} of {active.trials}
          </p>
        </div>
      ) : null}
    </figure>
  );
}
