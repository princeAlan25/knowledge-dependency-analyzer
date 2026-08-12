/**
 * Which step of the ramp a concept sits on.
 *
 * The graph used to say three things - mastered, not mastered, never assessed - in fill,
 * border and stroke pattern together. Borders are gone, so colour carries the verdict alone,
 * and it now carries more of it: five steps rather than two, so a learner at 0.20 and one at
 * 0.90 no longer look identical when both are below the line.
 *
 * Never-assessed is deliberately not a step. It is not a low score, it is the absence of one,
 * and the two must never blur - a graph that drew them alike would show the average learner's
 * ignorance as though it were this learner's failure. It gets a neutral fill and a hatch, so
 * the distinction survives greyscale and colour-vision deficiency, which is what the dashed
 * border used to do.
 */

import type { ComponentState } from "@entities/mastery-state/model";

export const HATCH = "hatch";

/** CSS custom properties, in order. Index 0 is the worst-performing step. */
const RAMP = ["--node-1", "--node-2", "--node-3", "--node-4", "--node-5"] as const;

/**
 * Boundaries between steps.
 *
 * The top one is the mastery threshold, so the palest step means exactly "counts as learned"
 * rather than "nearly". The rest divide what is left into even quarters; nothing in the model
 * privileges 0.25 or 0.50, and pretending otherwise would put meaning in a boundary that has
 * none.
 */
const CUTS = [0.25, 0.5, 0.75, 0.95] as const;

export function toneOf(state: ComponentState): string {
  if (state.kind === "unassessed") return HATCH;

  const step = CUTS.filter((cut) => state.posterior >= cut).length;
  return RAMP[Math.min(step, RAMP.length - 1)] ?? RAMP[0];
}

/** The `fill` or `stroke` value for a tone, ready to hand to SVG. */
export function paint(tone: string, hatchId: string): string {
  return tone === HATCH ? `url(#${hatchId})` : `var(${tone})`;
}
