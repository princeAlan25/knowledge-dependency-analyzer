/**
 * What a mark could mean, drawn against the line the decision is made on.
 *
 * The number version of this — "16.3% to 90.2%" — is accurate and lands on nobody. Drawn, the
 * point is immediate: a band that straddles the mastery threshold cannot decide mastery, and a
 * band that sits entirely on one side can. That is the whole judgement, in one glance.
 *
 * A range with a point estimate inside it, on a fixed 0–100 scale, so this is a band on a
 * track rather than a chart with axes. One series, so no legend: the caption names it. The
 * threshold is a reference rule, not data, so it is dashed and wears ink rather than the
 * series colour.
 *
 * Status is carried by the surrounding panel — a chip and a stripe — never by this hue, which
 * stays `--series-1` in both readings. Colour alone never says "this is a problem" here.
 */

import { useId } from "react";

import { cx } from "@shared/lib/cx";

import styles from "./MarkRangeGauge.module.css";

export interface MarkRangeGaugeProps {
  readonly lowest: number;
  readonly highest: number;
  readonly assumed: number;
  readonly threshold: number;
}

/**
 * What the band actually tells a teacher. Two different questions, and both must be answered.
 *
 * Whether the range crosses the mastery line, and whether it is narrow enough to be worth
 * anything. They come apart: 3 out of 8 on a real concept here spans 12% to 94%, which never
 * reaches the line — so the learner is certainly not yet at mastery — while saying almost
 * nothing about whether they are nearly there or nowhere near.
 *
 * An earlier version reported only the crossing, and would have captioned that case "enough to
 * place the learner" directly beneath a chip reading "Cannot settle it". Deciding it here,
 * from the numbers, is what stops the two disagreeing.
 */
function reading(lowest: number, highest: number, threshold: number): string {
  if (lowest < threshold && highest >= threshold) {
    return "The range crosses the line, so this mark cannot say whether they have learned it.";
  }
  if (highest - lowest > 0.33) {
    return highest < threshold
      ? "They are clearly not there yet — but the range is wide, so this mark says little about how close they are."
      : "They are clearly past the line, though the range is wide.";
  }
  return highest < threshold
    ? "A narrow range below the line: this mark places them, and they have not learned it yet."
    : "A narrow range above the line: this mark places them, and they have learned it.";
}

const WIDTH = 560;
const HEIGHT = 92;
const PAD = { left: 10, right: 10, top: 30 };
const TRACK_HEIGHT = 14;

function percent(value: number): string {
  return `${(value * 100).toFixed(0)}%`;
}

export function MarkRangeGauge({ lowest, highest, assumed, threshold }: MarkRangeGaugeProps) {
  const titleId = useId();
  const straddles = lowest < threshold && highest >= threshold;
  const caption = reading(lowest, highest, threshold);
  const trackWidth = WIDTH - PAD.left - PAD.right;
  const x = (value: number): number => PAD.left + value * trackWidth;
  const trackY = PAD.top;

  const bandLeft = x(Math.min(lowest, highest));
  const bandWidth = Math.max(2, Math.abs(x(highest) - x(lowest)));
  const thresholdX = x(threshold);

  // Labels flip inward near the edges so neither runs off the track.
  const lowAnchor = bandLeft < 40 ? "start" : "middle";
  const highAnchor = x(highest) > WIDTH - 40 ? "end" : "middle";

  return (
    <figure className={styles.figure}>
      <svg
        viewBox={`0 0 ${WIDTH.toString()} ${HEIGHT.toString()}`}
        className={styles.svg}
        role="img"
        aria-labelledby={titleId}
      >
        {/* Describes the picture only. The reading is in the figcaption below, which a screen
            reader reaches straight afterwards - repeating it here would say it twice. */}
        <title id={titleId}>
          {`This mark is consistent with a mastery estimate from ${percent(lowest)} to ${percent(highest)}, `}
          {`against the ${percent(threshold)} needed to count as learned.`}
        </title>

        {/* The region that counts as learned, shaded so the band's relation to it is visible
            without reading a number. */}
        <rect
          x={thresholdX}
          y={trackY - 8}
          width={WIDTH - PAD.right - thresholdX}
          height={TRACK_HEIGHT + 16}
          className={styles.masteredRegion}
        />

        <rect
          x={PAD.left}
          y={trackY}
          width={trackWidth}
          height={TRACK_HEIGHT}
          rx={TRACK_HEIGHT / 2}
          className={styles.track}
        />

        <rect
          x={bandLeft}
          y={trackY}
          width={bandWidth}
          height={TRACK_HEIGHT}
          rx={TRACK_HEIGHT / 2}
          className={styles.band}
        />

        {/* The reading the system will actually use, marked inside the range it sits in. */}
        <circle cx={x(assumed)} cy={trackY + TRACK_HEIGHT / 2} r={6} className={styles.assumed} />

        <line
          x1={thresholdX}
          x2={thresholdX}
          y1={trackY - 12}
          y2={trackY + TRACK_HEIGHT + 12}
          className={styles.threshold}
        />
        <text
          x={thresholdX}
          y={trackY - 17}
          className={styles.thresholdLabel}
          textAnchor={thresholdX > WIDTH - 90 ? "end" : "middle"}
        >
          counts as learned
        </text>

        <text x={bandLeft} y={trackY + TRACK_HEIGHT + 20} className={styles.end} textAnchor={lowAnchor}>
          {percent(lowest)}
        </text>
        <text
          x={x(highest)}
          y={trackY + TRACK_HEIGHT + 20}
          className={styles.end}
          textAnchor={highAnchor}
        >
          {percent(highest)}
        </text>

        <text x={PAD.left} y={HEIGHT - 4} className={styles.scale} textAnchor="start">
          knows none of it
        </text>
        <text x={WIDTH - PAD.right} y={HEIGHT - 4} className={styles.scale} textAnchor="end">
          knows it fully
        </text>
      </svg>

      <figcaption className={cx(styles.caption, straddles && styles.captionStraddles)}>
        {caption}
      </figcaption>
    </figure>
  );
}
