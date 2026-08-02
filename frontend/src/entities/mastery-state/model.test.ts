import { describe, expect, it } from "vitest";

import type { MasteryState, Trace, TraceStep } from "@shared/api/contracts";

import { buildStates, stateOf, tracePath } from "./model";

const THRESHOLD = 0.95;

const banked = (componentId: string, posterior: number): MasteryState => ({
  componentId,
  posterior,
  mastered: posterior >= THRESHOLD,
  probesServed: 4,
  evidence: "fitted",
  confirmedAt: "2026-08-02T00:00:00Z",
});

const step = (componentId: string, posterior: number, weak = false): TraceStep => ({
  componentId,
  depth: 0,
  posterior,
  evidence: "fitted",
  mastered: posterior >= THRESHOLD,
  discriminability: weak ? 0.4 : 0.8,
  weak,
});

const trace = (steps: TraceStep[]): Trace => ({
  studentId: "s1",
  failedComponentId: "top",
  haltReason: "gap_found",
  gapComponentId: "base",
  threshold: THRESHOLD,
  visited: steps.length,
  weakVerdicts: steps.filter((s) => s.weak).length,
  gapIsWeak: false,
  steps,
});

describe("buildStates", () => {
  it("reports a component nobody has probed as unassessed", () => {
    const states = buildStates([], null, THRESHOLD);
    expect(stateOf(states, "anything")).toEqual({ kind: "unassessed" });
  });

  it("keeps unassessed distinct from assessed-and-failed", () => {
    const states = buildStates([banked("a", 0.2)], null, THRESHOLD);

    expect(stateOf(states, "a").kind).toBe("assessed");
    expect(stateOf(states, "b").kind).toBe("unassessed");
  });

  it("takes banked components as evidence from an earlier session", () => {
    const states = buildStates([banked("a", 0.97)], null, THRESHOLD);
    const state = stateOf(states, "a");

    expect(state).toMatchObject({ kind: "assessed", mastered: true, source: "bank" });
  });

  it("lets this trace override what the bank said", () => {
    const states = buildStates([banked("a", 0.2)], trace([step("a", 0.98)]), THRESHOLD);
    const state = stateOf(states, "a");

    expect(state).toMatchObject({ kind: "assessed", mastered: true, source: "trace" });
  });

  it("carries the weak flag from the trace", () => {
    const states = buildStates([], trace([step("a", 0.2, true)]), THRESHOLD);

    expect(stateOf(states, "a")).toMatchObject({ weak: true });
  });

  it("claims nothing about discriminability for a banked component", () => {
    const states = buildStates([banked("a", 0.97)], null, THRESHOLD);

    expect(stateOf(states, "a")).toMatchObject({ weak: false, source: "bank" });
  });

  it("decides mastery against the threshold the trace was run at", () => {
    const states = buildStates([], trace([step("a", 0.9)]), 0.85);

    expect(stateOf(states, "a")).toMatchObject({ mastered: true });
  });

  it("keeps components the trace never visited out of the trace path", () => {
    const path = tracePath(trace([step("a", 0.2), step("b", 0.99)]));

    expect(path).toEqual(new Set(["a", "b"]));
  });

  it("treats no trace as an empty path rather than as an error", () => {
    expect(tracePath(null).size).toBe(0);
  });
});
