/**
 * What the dashboard knows about one component for one learner.
 *
 * Three states, not two. "Not assessed" is a first-class answer and must stay visually
 * distinct from "assessed and not mastered": the system's whole argument is that it says what
 * it knows and how it knows it, and a dashboard that painted unassessed components in the
 * same colour as failed ones would be inventing evidence about a learner.
 */

import type { MasteryState, Trace } from "@shared/api/contracts";

export type ComponentState =
  | {
      readonly kind: "assessed";
      readonly mastered: boolean;
      readonly posterior: number;
      /** True when the parameters can barely tell mastery from guessing. See ADR-0008. */
      readonly weak: boolean;
      /** Whether the evidence came from this trace or from an earlier banked session. */
      readonly source: "trace" | "bank";
    }
  | { readonly kind: "unassessed" };

export const UNASSESSED: ComponentState = { kind: "unassessed" };

/**
 * Combine what an earlier session banked with what this trace just found.
 *
 * The trace wins where both speak. It probed the learner moments ago; the bank is a record of
 * what was true last time, and seeding priors from it is exactly how the trace already took it
 * into account.
 */
export function buildStates(
  banked: readonly MasteryState[],
  trace: Trace | null,
  threshold: number,
): Map<string, ComponentState> {
  const states = new Map<string, ComponentState>();

  for (const entry of banked) {
    states.set(entry.componentId, {
      kind: "assessed",
      mastered: entry.mastered,
      posterior: entry.posterior,
      // The bank stores no discriminability, so nothing is claimed about it here. A trace
      // covering the same component will overwrite this with the real value.
      weak: false,
      source: "bank",
    });
  }

  for (const step of trace?.steps ?? []) {
    states.set(step.componentId, {
      kind: "assessed",
      mastered: step.posterior >= threshold,
      posterior: step.posterior,
      weak: step.weak,
      source: "trace",
    });
  }

  return states;
}

export function stateOf(
  states: ReadonlyMap<string, ComponentState>,
  componentId: string,
): ComponentState {
  return states.get(componentId) ?? UNASSESSED;
}

/** The components the trace walked, in the order it walked them. */
export function tracePath(trace: Trace | null): Set<string> {
  return new Set((trace?.steps ?? []).map((step) => step.componentId));
}
