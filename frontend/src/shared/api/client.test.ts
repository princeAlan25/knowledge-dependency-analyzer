import { describe, expect, it } from "vitest";

import { toEvaluationResults, toGraph, toStudentMastery, toTrace } from "./client";
import { MalformedResponseError } from "./parse";

const EVALUATION_BODY = {
  predictive_accuracy: [
    {
      provenance: {
        artifact: "predictive_accuracy_a.json",
        study: "predictive_accuracy",
        commit: "abc1234-dirty",
        reproducible: false,
        seed: 20260801,
        started_utc: "20260730T115119Z",
        duration_seconds: 1428,
        dataset: {
          name: "junyi_2015_chang",
          rows: 25925992,
          problem_log_sha256: "a7c9",
          reduced_parquet_sha256: "67f7",
          reduced_by_commit: "2a76",
        },
      },
      partial: false,
      metrics: {
        weighted_component_auc: 0.6644,
        mean_component_auc: 0.7093,
        median_component_auc: 0.7096,
        pooled_auc: 0.783,
        rmse: 0.3382,
        components_scored: 527,
        components_skipped: 0,
        predictions: 5143255,
      },
      preprocessing: {
        split_unit: "student",
        heldout_fraction: 0.2,
        minimum_students: 50,
        minimum_sequence: 15,
        num_fits: 5,
        components_in_log: 722,
        components_fittable: 527,
        components_targeted: 527,
      },
      per_component: [
        {
          component: "absolute_value",
          auc: 0.68,
          rmse: 0.21,
          predictions: 23538,
          test_students: 1341,
          train_students: 5363,
          guesses: 0.4637,
          slips: 0.0301,
          prior: 0.7256,
          learns: 0.3974,
        },
      ],
    },
  ],
  gap_localisation: [],
  not_measured: [{ study: "usability", reason: "Not yet measured." }],
  unreadable: [],
};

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

  it("carries an evaluation run's provenance through unchanged", () => {
    const results = toEvaluationResults(EVALUATION_BODY);
    const run = results.predictiveAccuracy[0]!;

    expect(run.provenance.commit).toBe("abc1234-dirty");
    expect(run.provenance.reproducible).toBe(false);
    expect(run.provenance.dataset.reducedByCommit).toBe("2a76");
    expect(run.metrics.weightedComponentAuc).toBe(0.6644);
  });

  it("reads an absent verdict breakdown as null, never as an empty measurement", () => {
    const body = {
      ...EVALUATION_BODY,
      gap_localisation: [
        {
          provenance: EVALUATION_BODY.predictive_accuracy[0]!.provenance,
          configuration: {
            learners_requested: 200,
            learners_simulated: 200,
            thresholds: [0.95],
            budgets: [20],
            reference_threshold: 0.95,
            probes_per_component: 15,
            responses_per_component: 15,
            minimum_estimable_ancestors: 3,
            components_in_graph: 835,
            edges_in_graph: 978,
            candidate_failed_components: 681,
            parameters_fitted: 527,
            parameters_pooled: 308,
          },
          per_threshold: [
            {
              threshold: 0.95,
              per_budget: [
                {
                  budget: 20,
                  trials: 200,
                  exact: 2,
                  exact_rate: 0.01,
                  exact_rate_low: 0.0027,
                  exact_rate_high: 0.0357,
                  mean_probes: 4.3,
                  median_probes: 5,
                  mean_visited: 8.315,
                  budget_exhausted: 150,
                  fitted_trials: 154,
                  fitted_exact: 1,
                  pooled_trials: 46,
                  pooled_exact: 1,
                },
              ],
            },
          ],
        },
      ],
    };

    const point = toEvaluationResults(body).gapLocalisation[0]!.perThreshold[0]!.perBudget[0]!;

    expect(point.verdicts).toBeNull();
    expect(point.gapParametersByVerdict).toBeNull();
    expect(point.exactRate).toBe(0.01);
  });

  it("keeps the reason a study has not been measured", () => {
    const results = toEvaluationResults(EVALUATION_BODY);

    expect(results.notMeasured[0]).toEqual({ study: "usability", reason: "Not yet measured." });
  });
});
