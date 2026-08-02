import { describe, expect, it } from "vitest";

import { toGraph, toStudentMastery, toTrace } from "./client";
import { MalformedResponseError } from "./parse";

const GRAPH_BODY = {
  statistics: { components: 3, edges: 2, roots: 1, leaves: 1, isolated: 0, max_depth: 2 },
  component_ids: ["a", "b", "c"],
  edges: [{ prerequisite_id: "a", dependent_id: "b" }],
};

const TRACE_BODY = {
  student_id: "s1",
  failed_component_id: "c",
  halt_reason: "gap_found",
  gap_component_id: "a",
  threshold: 0.95,
  visited: 2,
  weak_verdicts: 1,
  gap_is_weak: false,
  steps: [
    {
      component_id: "c",
      depth: 0,
      posterior: 0.1,
      evidence: "fitted",
      mastered: false,
      discriminability: 0.42,
      weak: true,
    },
  ],
};

describe("response conversion", () => {
  it("renames the API's snake_case to the names this codebase uses", () => {
    const graph = toGraph(GRAPH_BODY);

    expect(graph.statistics.maxDepth).toBe(2);
    expect(graph.edges[0]).toEqual({ prerequisiteId: "a", dependentId: "b" });
  });

  it("carries the discriminability fields through a trace", () => {
    const trace = toTrace(TRACE_BODY);

    expect(trace.weakVerdicts).toBe(1);
    expect(trace.gapIsWeak).toBe(false);
    expect(trace.steps[0]!.weak).toBe(true);
    expect(trace.steps[0]!.discriminability).toBeCloseTo(0.42);
  });

  it("keeps a null gap null rather than turning it into a string", () => {
    expect(toTrace({ ...TRACE_BODY, gap_component_id: null }).gapComponentId).toBeNull();
  });

  it("reads an empty concept bank as an empty list", () => {
    expect(toStudentMastery({ student_id: "s1", assessed: [] }).assessed).toEqual([]);
  });

  it("names the missing field rather than yielding undefined", () => {
    const withoutThreshold: Record<string, unknown> = { ...TRACE_BODY };
    delete withoutThreshold.threshold;

    expect(() => toTrace(withoutThreshold)).toThrow(MalformedResponseError);
    expect(() => toTrace(withoutThreshold)).toThrow(/trace\.threshold/);
  });

  it("names the offending element inside an array", () => {
    const body = { ...TRACE_BODY, steps: [{ ...TRACE_BODY.steps[0], posterior: "high" }] };

    expect(() => toTrace(body)).toThrow(/trace\.steps\[0\]\.posterior/);
  });

  it("rejects an evidence source it does not know", () => {
    const body = { ...TRACE_BODY, steps: [{ ...TRACE_BODY.steps[0], evidence: "vibes" }] };

    expect(() => toTrace(body)).toThrow(/one of fitted, pooled, none/);
  });

  it("rejects a response that is not an object at all", () => {
    expect(() => toGraph("nope")).toThrow(MalformedResponseError);
  });

  it("treats NaN as malformed rather than as a number", () => {
    expect(() => toTrace({ ...TRACE_BODY, threshold: Number.NaN })).toThrow(/trace\.threshold/);
  });
});
