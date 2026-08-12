/**
 * The one place the frontend talks to the backend.
 *
 * The API speaks snake_case and this codebase speaks camelCase, so the conversion happens
 * here and nowhere else. A component that received raw API objects would spread that
 * boundary across every file that touched one.
 *
 * Responses are narrowed rather than cast: see `parse.ts` for why.
 */

import type {
  Agreement,
  Assessment,
  BudgetPoint,
  Candidate,
  ComponentHistory,
  ConceptOutcomes,
  Diagnosis,
  EvaluationResults,
  Explanation,
  ExplanationTopic,
  EvidenceSource,
  GapLocalisationRun,
  GapParameters,
  LearnerEvidence,
  LearnerJourney,
  LearnerSummary,
  Mark,
  MarkBounds,
  MasteryState,
  PredictiveAccuracyRun,
  RecordAttemptsResult,
  RecordedMark,
  RecordMarksResult,
  RegisteredLearner,
  PrerequisiteEdge,
  PrerequisiteGraph,
  Provenance,
  Review,
  RunProvenance,
  StudentMastery,
  Trace,
  TraceStep,
  Verdict,
  YearGroup,
} from "./contracts";
import {
  asArray,
  asBoolean,
  asNullableString,
  asNumber,
  asOneOf,
  asRecord,
  asString,
  asStringArray,
} from "./parse";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly title: string,
    detail: string,
  ) {
    super(detail);
    this.name = "ApiError";
  }
}

const BASE = "/api/v1";
const EVIDENCE_SOURCES = ["fitted", "pooled", "none"] as const satisfies readonly EvidenceSource[];
const HALT_REASONS = ["gap_found", "all_mastered"] as const;
const VERDICTS = ["accept", "reject", "reverse"] as const satisfies readonly Verdict[];

async function request(path: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });

  if (!response.ok) {
    // The backend returns {title, detail} for domain errors and FastAPI's own shape for
    // validation failures. Neither is guaranteed, so both are read on a best-effort basis
    // and the status is the fallback.
    let title = "request_failed";
    let detail = `${String(response.status)} ${response.statusText}`;
    try {
      const body = asRecord(await response.json(), "error");
      if (typeof body.title === "string") title = body.title;
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // A non-JSON error body is not itself worth surfacing over the status code.
    }
    throw new ApiError(response.status, title, detail);
  }

  return response.json();
}

function toEdge(value: unknown, path: string): PrerequisiteEdge {
  const edge = asRecord(value, path);
  return {
    prerequisiteId: asString(edge.prerequisite_id, `${path}.prerequisite_id`),
    dependentId: asString(edge.dependent_id, `${path}.dependent_id`),
  };
}

export function toGraph(value: unknown): PrerequisiteGraph {
  const body = asRecord(value, "graph");
  const statistics = asRecord(body.statistics, "graph.statistics");
  return {
    statistics: {
      components: asNumber(statistics.components, "graph.statistics.components"),
      edges: asNumber(statistics.edges, "graph.statistics.edges"),
      roots: asNumber(statistics.roots, "graph.statistics.roots"),
      leaves: asNumber(statistics.leaves, "graph.statistics.leaves"),
      isolated: asNumber(statistics.isolated, "graph.statistics.isolated"),
      maxDepth: asNumber(statistics.max_depth, "graph.statistics.max_depth"),
    },
    componentIds: asStringArray(body.component_ids, "graph.component_ids"),
    edges: asArray(body.edges, "graph.edges").map((edge, index) =>
      toEdge(edge, `graph.edges[${String(index)}]`),
    ),
  };
}

function toStep(value: unknown, path: string): TraceStep {
  const step = asRecord(value, path);
  return {
    componentId: asString(step.component_id, `${path}.component_id`),
    depth: asNumber(step.depth, `${path}.depth`),
    posterior: asNumber(step.posterior, `${path}.posterior`),
    evidence: asOneOf(step.evidence, EVIDENCE_SOURCES, `${path}.evidence`),
    mastered: asBoolean(step.mastered, `${path}.mastered`),
    discriminability: asNumber(step.discriminability, `${path}.discriminability`),
    weak: asBoolean(step.weak, `${path}.weak`),
  };
}

export function toTrace(value: unknown): Trace {
  const body = asRecord(value, "trace");
  return {
    studentId: asString(body.student_id, "trace.student_id"),
    failedComponentId: asString(body.failed_component_id, "trace.failed_component_id"),
    haltReason: asOneOf(body.halt_reason, HALT_REASONS, "trace.halt_reason"),
    gapComponentId: asNullableString(body.gap_component_id, "trace.gap_component_id"),
    threshold: asNumber(body.threshold, "trace.threshold"),
    visited: asNumber(body.visited, "trace.visited"),
    weakVerdicts: asNumber(body.weak_verdicts, "trace.weak_verdicts"),
    gapIsWeak: asBoolean(body.gap_is_weak, "trace.gap_is_weak"),
    steps: asArray(body.steps, "trace.steps").map((step, index) =>
      toStep(step, `trace.steps[${String(index)}]`),
    ),
  };
}

function toMasteryState(value: unknown, path: string): MasteryState {
  const entry = asRecord(value, path);
  return {
    componentId: asString(entry.component_id, `${path}.component_id`),
    posterior: asNumber(entry.posterior, `${path}.posterior`),
    mastered: asBoolean(entry.mastered, `${path}.mastered`),
    probesServed: asNumber(entry.probes_served, `${path}.probes_served`),
    evidence: asOneOf(entry.evidence, EVIDENCE_SOURCES, `${path}.evidence`),
    confirmedAt: asString(entry.confirmed_at, `${path}.confirmed_at`),
  };
}

export function toStudentMastery(value: unknown): StudentMastery {
  const body = asRecord(value, "mastery");
  return {
    studentId: asString(body.student_id, "mastery.student_id"),
    assessed: asArray(body.assessed, "mastery.assessed").map((entry, index) =>
      toMasteryState(entry, `mastery.assessed[${String(index)}]`),
    ),
  };
}

function toProvenance(value: unknown, path: string): Provenance {
  const provenance = asRecord(value, path);
  return {
    model: asString(provenance.model, `${path}.model`),
    promptVersion: asString(provenance.prompt_version, `${path}.prompt_version`),
    temperature: asNumber(provenance.temperature, `${path}.temperature`),
    requestedAt: asString(provenance.requested_at, `${path}.requested_at`),
    rawResponse: asString(provenance.raw_response, `${path}.raw_response`),
  };
}

export function toCandidate(value: unknown): Candidate {
  const body = asRecord(value, "candidate");
  return {
    subDomain: asString(body.sub_domain, "candidate.sub_domain"),
    source: asString(body.source, "candidate.source"),
    concepts: asArray(body.concepts, "candidate.concepts").map((entry, index) => {
      const path = `candidate.concepts[${String(index)}]`;
      const concept = asRecord(entry, path);
      return {
        conceptId: asString(concept.concept_id, `${path}.concept_id`),
        displayName: asString(concept.display_name, `${path}.display_name`),
      };
    }),
    edges: asArray(body.edges, "candidate.edges").map((entry, index) => {
      const path = `candidate.edges[${String(index)}]`;
      const edge = asRecord(entry, path);
      return {
        prerequisiteId: asString(edge.prerequisite_id, `${path}.prerequisite_id`),
        dependentId: asString(edge.dependent_id, `${path}.dependent_id`),
        relation: asString(edge.relation, `${path}.relation`),
        confidence: asNumber(edge.confidence, `${path}.confidence`),
        provenance: toProvenance(edge.provenance, `${path}.provenance`),
      };
    }),
    removed: asArray(body.removed, "candidate.removed").map((entry, index) => {
      const path = `candidate.removed[${String(index)}]`;
      const removed = asRecord(entry, path);
      return {
        prerequisiteId: asString(removed.prerequisite_id, `${path}.prerequisite_id`),
        dependentId: asString(removed.dependent_id, `${path}.dependent_id`),
        reason: asString(removed.reason, `${path}.reason`),
        detail: asString(removed.detail, `${path}.detail`),
        confidence: asNumber(removed.confidence, `${path}.confidence`),
      };
    }),
  };
}

function toReview(value: unknown, path: string): Review {
  const review = asRecord(value, path);
  return {
    reviewer: asString(review.reviewer, `${path}.reviewer`),
    prerequisiteId: asString(review.prerequisite_id, `${path}.prerequisite_id`),
    dependentId: asString(review.dependent_id, `${path}.dependent_id`),
    verdict: asOneOf(review.verdict, VERDICTS, `${path}.verdict`),
    note: asString(review.note, `${path}.note`),
    reviewedAt: asString(review.reviewed_at, `${path}.reviewed_at`),
  };
}

export function toAgreement(value: unknown): Agreement {
  const body = asRecord(value, "agreement");
  return {
    subDomain: asString(body.sub_domain, "agreement.sub_domain"),
    modelExpert: asArray(body.model_expert, "agreement.model_expert").map((entry, index) => {
      const path = `agreement.model_expert[${String(index)}]`;
      const result = asRecord(entry, path);
      return {
        reviewer: asString(result.reviewer, `${path}.reviewer`),
        reviewed: asNumber(result.reviewed, `${path}.reviewed`),
        accepted: asNumber(result.accepted, `${path}.accepted`),
        rejected: asNumber(result.rejected, `${path}.rejected`),
        reversedCount: asNumber(result.reversed_count, `${path}.reversed_count`),
        proposed: asNumber(result.proposed, `${path}.proposed`),
        acceptanceRate: asNumber(result.acceptance_rate, `${path}.acceptance_rate`),
        directionErrorRate: asNumber(result.direction_error_rate, `${path}.direction_error_rate`),
        coverage: asNumber(result.coverage, `${path}.coverage`),
      };
    }),
    interRater: asArray(body.inter_rater, "agreement.inter_rater").map((entry, index) => {
      const path = `agreement.inter_rater[${String(index)}]`;
      const result = asRecord(entry, path);
      return {
        first: asString(result.first, `${path}.first`),
        second: asString(result.second, `${path}.second`),
        compared: asNumber(result.compared, `${path}.compared`),
        agreed: asNumber(result.agreed, `${path}.agreed`),
        rawAgreement: asNumber(result.raw_agreement, `${path}.raw_agreement`),
        kappa: asNumber(result.kappa, `${path}.kappa`),
      };
    }),
    interRaterNote: asNullableString(body.inter_rater_note, "agreement.inter_rater_note"),
  };
}

export async function fetchCandidate(subDomain: string): Promise<Candidate> {
  return toCandidate(await request(`/curriculum/${encodeURIComponent(subDomain)}`));
}

export async function fetchReviews(subDomain: string): Promise<Review[]> {
  const body = await request(`/curriculum/${encodeURIComponent(subDomain)}/reviews`);
  return asArray(body, "reviews").map((entry, index) => toReview(entry, `reviews[${String(index)}]`));
}

export async function fetchAgreement(subDomain: string): Promise<Agreement> {
  return toAgreement(await request(`/curriculum/${encodeURIComponent(subDomain)}/agreement`));
}

export async function recordReview(
  subDomain: string,
  review: {
    reviewer: string;
    prerequisiteId: string;
    dependentId: string;
    verdict: Verdict;
    note: string;
  },
): Promise<Review> {
  return toReview(
    await request(`/curriculum/${encodeURIComponent(subDomain)}/reviews`, {
      method: "PUT",
      body: JSON.stringify({
        reviewer: review.reviewer,
        prerequisite_id: review.prerequisiteId,
        dependent_id: review.dependentId,
        verdict: review.verdict,
        note: review.note,
      }),
    }),
    "review",
  );
}

export async function fetchGraph(): Promise<PrerequisiteGraph> {
  return toGraph(await request("/graph"));
}

export async function fetchStudentMastery(studentId: string): Promise<StudentMastery> {
  return toStudentMastery(await request(`/students/${encodeURIComponent(studentId)}/mastery`));
}

function toAssessment(value: unknown, path: string): Assessment {
  const entry = asRecord(value, path);
  return {
    prior: asNumber(entry.prior, `${path}.prior`),
    posterior: asNumber(entry.posterior, `${path}.posterior`),
    mastered: asBoolean(entry.mastered, `${path}.mastered`),
    probesServed: asNumber(entry.probes_served, `${path}.probes_served`),
    evidence: asOneOf(entry.evidence, EVIDENCE_SOURCES, `${path}.evidence`),
    sessionId: asString(entry.session_id, `${path}.session_id`),
    observedAt: asString(entry.observed_at, `${path}.observed_at`),
  };
}

function toComponentHistory(value: unknown, path: string): ComponentHistory {
  const entry = asRecord(value, path);
  return {
    componentId: asString(entry.component_id, `${path}.component_id`),
    mastered: asBoolean(entry.mastered, `${path}.mastered`),
    sessions: asNumber(entry.sessions, `${path}.sessions`),
    totalProbes: asNumber(entry.total_probes, `${path}.total_probes`),
    firstSeen: asString(entry.first_seen, `${path}.first_seen`),
    assessments: asArray(entry.assessments, `${path}.assessments`).map((item, index) =>
      toAssessment(item, `${path}.assessments[${index.toString()}]`),
    ),
  };
}

export function toJourney(value: unknown): LearnerJourney {
  const body = asRecord(value, "journey");
  return {
    studentId: asString(body.student_id, "journey.student_id"),
    componentsAssessed: asNumber(body.components_assessed, "journey.components_assessed"),
    componentsMastered: asNumber(body.components_mastered, "journey.components_mastered"),
    totalProbes: asNumber(body.total_probes, "journey.total_probes"),
    firstSeen: asNullableString(body.first_seen, "journey.first_seen"),
    lastSeen: asNullableString(body.last_seen, "journey.last_seen"),
    bankedComponents: asNumber(body.banked_components, "journey.banked_components"),
    areas: asArray(body.areas, "journey.areas").map((area, index) => {
      const path = `journey.areas[${index.toString()}]`;
      const entry = asRecord(area, path);
      return {
        area: asString(entry.area, `${path}.area`),
        assessed: asNumber(entry.assessed, `${path}.assessed`),
        mastered: asNumber(entry.mastered, `${path}.mastered`),
        topics: asArray(entry.topics, `${path}.topics`).map((topic, topicIndex) => {
          const topicPath = `${path}.topics[${topicIndex.toString()}]`;
          const found = asRecord(topic, topicPath);
          return {
            topic: asString(found.topic, `${topicPath}.topic`),
            assessed: asNumber(found.assessed, `${topicPath}.assessed`),
            mastered: asNumber(found.mastered, `${topicPath}.mastered`),
            components: asArray(found.components, `${topicPath}.components`).map(
              (component, componentIndex) =>
                toComponentHistory(
                  component,
                  `${topicPath}.components[${componentIndex.toString()}]`,
                ),
            ),
          };
        }),
      };
    }),
    sessions: asArray(body.sessions, "journey.sessions").map((session, index) => {
      const path = `journey.sessions[${index.toString()}]`;
      const entry = asRecord(session, path);
      return {
        sessionId: asString(entry.session_id, `${path}.session_id`),
        startedAt: asString(entry.started_at, `${path}.started_at`),
        components: asNumber(entry.components, `${path}.components`),
        probesServed: asNumber(entry.probes_served, `${path}.probes_served`),
        mastered: asNumber(entry.mastered, `${path}.mastered`),
      };
    }),
  };
}

export function toLearnerList(value: unknown): LearnerSummary[] {
  const body = asRecord(value, "learners");
  return asArray(body.learners, "learners.learners").map((item, index) => {
    const path = `learners.learners[${index.toString()}]`;
    const entry = asRecord(item, path);
    return {
      studentId: asString(entry.student_id, `${path}.student_id`),
      componentsAssessed: asNumber(entry.components_assessed, `${path}.components_assessed`),
      componentsMastered: asNumber(entry.components_mastered, `${path}.components_mastered`),
      sessions: asNumber(entry.sessions, `${path}.sessions`),
      lastSeen: asNullableString(entry.last_seen, `${path}.last_seen`),
    };
  });
}

export async function fetchLearners(): Promise<LearnerSummary[]> {
  return toLearnerList(await request("/students"));
}

export async function fetchJourney(studentId: string): Promise<LearnerJourney> {
  return toJourney(await request(`/students/${encodeURIComponent(studentId)}/journey`));
}

function toRunProvenance(value: unknown, path: string): RunProvenance {
  const entry = asRecord(value, path);
  const dataset = asRecord(entry.dataset, `${path}.dataset`);
  return {
    artifact: asString(entry.artifact, `${path}.artifact`),
    study: asString(entry.study, `${path}.study`),
    commit: asString(entry.commit, `${path}.commit`),
    reproducible: asBoolean(entry.reproducible, `${path}.reproducible`),
    seed: asNumber(entry.seed, `${path}.seed`),
    startedUtc: asString(entry.started_utc, `${path}.started_utc`),
    durationSeconds: asNumber(entry.duration_seconds, `${path}.duration_seconds`),
    dataset: {
      name: asString(dataset.name, `${path}.dataset.name`),
      rows: asNumber(dataset.rows, `${path}.dataset.rows`),
      problemLogSha256: asString(dataset.problem_log_sha256, `${path}.dataset.problem_log_sha256`),
      reducedParquetSha256: asString(
        dataset.reduced_parquet_sha256,
        `${path}.dataset.reduced_parquet_sha256`,
      ),
      reducedByCommit: asString(dataset.reduced_by_commit, `${path}.dataset.reduced_by_commit`),
    },
  };
}

/** Counts keyed by verdict, absent where the run did not record them. */
function toNumberMap(value: unknown, path: string): Record<string, number> | null {
  if (value === null || value === undefined) return null;
  const entry = asRecord(value, path);
  return Object.fromEntries(
    Object.entries(entry).map(([key, item]) => [key, asNumber(item, `${path}.${key}`)]),
  );
}

function toGapParameterMap(value: unknown, path: string): Record<string, GapParameters> | null {
  if (value === null || value === undefined) return null;
  const entry = asRecord(value, path);
  return Object.fromEntries(
    Object.entries(entry).map(([key, item]) => {
      const parameters = asRecord(item, `${path}.${key}`);
      return [
        key,
        {
          n: asNumber(parameters.n, `${path}.${key}.n`),
          guesses: asNumber(parameters.guesses, `${path}.${key}.guesses`),
          slips: asNumber(parameters.slips, `${path}.${key}.slips`),
          prior: asNumber(parameters.prior, `${path}.${key}.prior`),
          learns: asNumber(parameters.learns, `${path}.${key}.learns`),
        },
      ];
    }),
  );
}

function toBudgetPoint(value: unknown, path: string): BudgetPoint {
  const entry = asRecord(value, path);
  return {
    budget: asNumber(entry.budget, `${path}.budget`),
    trials: asNumber(entry.trials, `${path}.trials`),
    exact: asNumber(entry.exact, `${path}.exact`),
    exactRate: asNumber(entry.exact_rate, `${path}.exact_rate`),
    exactRateLow: asNumber(entry.exact_rate_low, `${path}.exact_rate_low`),
    exactRateHigh: asNumber(entry.exact_rate_high, `${path}.exact_rate_high`),
    meanProbes: asNumber(entry.mean_probes, `${path}.mean_probes`),
    medianProbes: asNumber(entry.median_probes, `${path}.median_probes`),
    meanVisited: asNumber(entry.mean_visited, `${path}.mean_visited`),
    budgetExhausted: asNumber(entry.budget_exhausted, `${path}.budget_exhausted`),
    fittedTrials: asNumber(entry.fitted_trials, `${path}.fitted_trials`),
    fittedExact: asNumber(entry.fitted_exact, `${path}.fitted_exact`),
    pooledTrials: asNumber(entry.pooled_trials, `${path}.pooled_trials`),
    pooledExact: asNumber(entry.pooled_exact, `${path}.pooled_exact`),
    verdicts: toNumberMap(entry.verdicts, `${path}.verdicts`),
    gapParametersByVerdict: toGapParameterMap(
      entry.gap_parameters_by_verdict,
      `${path}.gap_parameters_by_verdict`,
    ),
  };
}

function toPredictiveRun(value: unknown, path: string): PredictiveAccuracyRun {
  const entry = asRecord(value, path);
  const metrics = asRecord(entry.metrics, `${path}.metrics`);
  const preprocessing = asRecord(entry.preprocessing, `${path}.preprocessing`);
  return {
    provenance: toRunProvenance(entry.provenance, `${path}.provenance`),
    partial: asBoolean(entry.partial, `${path}.partial`),
    metrics: {
      weightedComponentAuc: asNumber(
        metrics.weighted_component_auc,
        `${path}.metrics.weighted_component_auc`,
      ),
      meanComponentAuc: asNumber(metrics.mean_component_auc, `${path}.metrics.mean_component_auc`),
      medianComponentAuc: asNumber(
        metrics.median_component_auc,
        `${path}.metrics.median_component_auc`,
      ),
      pooledAuc: asNumber(metrics.pooled_auc, `${path}.metrics.pooled_auc`),
      rmse: asNumber(metrics.rmse, `${path}.metrics.rmse`),
      componentsScored: asNumber(metrics.components_scored, `${path}.metrics.components_scored`),
      componentsSkipped: asNumber(metrics.components_skipped, `${path}.metrics.components_skipped`),
      predictions: asNumber(metrics.predictions, `${path}.metrics.predictions`),
    },
    preprocessing: {
      splitUnit: asString(preprocessing.split_unit, `${path}.preprocessing.split_unit`),
      heldoutFraction: asNumber(
        preprocessing.heldout_fraction,
        `${path}.preprocessing.heldout_fraction`,
      ),
      minimumStudents: asNumber(
        preprocessing.minimum_students,
        `${path}.preprocessing.minimum_students`,
      ),
      minimumSequence: asNumber(
        preprocessing.minimum_sequence,
        `${path}.preprocessing.minimum_sequence`,
      ),
      numFits: asNumber(preprocessing.num_fits, `${path}.preprocessing.num_fits`),
      componentsInLog: asNumber(
        preprocessing.components_in_log,
        `${path}.preprocessing.components_in_log`,
      ),
      componentsFittable: asNumber(
        preprocessing.components_fittable,
        `${path}.preprocessing.components_fittable`,
      ),
      componentsTargeted: asNumber(
        preprocessing.components_targeted,
        `${path}.preprocessing.components_targeted`,
      ),
    },
    perComponent: asArray(entry.per_component, `${path}.per_component`).map((item, index) => {
      const componentPath = `${path}.per_component[${index.toString()}]`;
      const component = asRecord(item, componentPath);
      return {
        component: asString(component.component, `${componentPath}.component`),
        auc: asNumber(component.auc, `${componentPath}.auc`),
        rmse: asNumber(component.rmse, `${componentPath}.rmse`),
        predictions: asNumber(component.predictions, `${componentPath}.predictions`),
        testStudents: asNumber(component.test_students, `${componentPath}.test_students`),
        trainStudents: asNumber(component.train_students, `${componentPath}.train_students`),
        guesses: asNumber(component.guesses, `${componentPath}.guesses`),
        slips: asNumber(component.slips, `${componentPath}.slips`),
        prior: asNumber(component.prior, `${componentPath}.prior`),
        learns: asNumber(component.learns, `${componentPath}.learns`),
      };
    }),
  };
}

function toGapRun(value: unknown, path: string): GapLocalisationRun {
  const entry = asRecord(value, path);
  const configuration = asRecord(entry.configuration, `${path}.configuration`);
  const numbers = (key: string): number[] =>
    asArray(configuration[key], `${path}.configuration.${key}`).map((item, index) =>
      asNumber(item, `${path}.configuration.${key}[${index.toString()}]`),
    );
  const count = (key: string): number =>
    asNumber(configuration[key], `${path}.configuration.${key}`);
  return {
    provenance: toRunProvenance(entry.provenance, `${path}.provenance`),
    configuration: {
      learnersRequested: count("learners_requested"),
      learnersSimulated: count("learners_simulated"),
      thresholds: numbers("thresholds"),
      budgets: numbers("budgets"),
      referenceThreshold: count("reference_threshold"),
      probesPerComponent: count("probes_per_component"),
      responsesPerComponent: count("responses_per_component"),
      minimumEstimableAncestors: count("minimum_estimable_ancestors"),
      componentsInGraph: count("components_in_graph"),
      edgesInGraph: count("edges_in_graph"),
      candidateFailedComponents: count("candidate_failed_components"),
      parametersFitted: count("parameters_fitted"),
      parametersPooled: count("parameters_pooled"),
    },
    perThreshold: asArray(entry.per_threshold, `${path}.per_threshold`).map((item, index) => {
      const sweepPath = `${path}.per_threshold[${index.toString()}]`;
      const sweep = asRecord(item, sweepPath);
      return {
        threshold: asNumber(sweep.threshold, `${sweepPath}.threshold`),
        perBudget: asArray(sweep.per_budget, `${sweepPath}.per_budget`).map((point, pointIndex) =>
          toBudgetPoint(point, `${sweepPath}.per_budget[${pointIndex.toString()}]`),
        ),
      };
    }),
  };
}

export function toEvaluationResults(value: unknown): EvaluationResults {
  const body = asRecord(value, "evaluation");
  const named = (key: string, path: string): { study: string; reason: string }[] =>
    asArray(body[key], path).map((item, index) => {
      const entryPath = `${path}[${index.toString()}]`;
      const entry = asRecord(item, entryPath);
      return {
        study: asString(entry.study, `${entryPath}.study`),
        reason: asString(entry.reason, `${entryPath}.reason`),
      };
    });
  return {
    predictiveAccuracy: asArray(body.predictive_accuracy, "evaluation.predictive_accuracy").map(
      (item, index) =>
        toPredictiveRun(item, `evaluation.predictive_accuracy[${index.toString()}]`),
    ),
    gapLocalisation: asArray(body.gap_localisation, "evaluation.gap_localisation").map(
      (item, index) => toGapRun(item, `evaluation.gap_localisation[${index.toString()}]`),
    ),
    notMeasured: named("not_measured", "evaluation.not_measured"),
    unreadable: asArray(body.unreadable, "evaluation.unreadable").map((item, index) => {
      const entryPath = `evaluation.unreadable[${index.toString()}]`;
      const entry = asRecord(item, entryPath);
      return {
        artifact: asString(entry.artifact, `${entryPath}.artifact`),
        reason: asString(entry.reason, `${entryPath}.reason`),
      };
    }),
  };
}

export async function fetchEvaluationResults(): Promise<EvaluationResults> {
  return toEvaluationResults(await request("/evaluation/studies"));
}

const YEAR_GROUPS = ["S1", "S2", "S3"] as const satisfies readonly YearGroup[];

function toRegisteredLearner(value: unknown, path: string): RegisteredLearner {
  const entry = asRecord(value, path);
  return {
    code: asString(entry.code, `${path}.code`),
    yearGroup: asOneOf(entry.year_group, YEAR_GROUPS, `${path}.year_group`),
    classLabel: asString(entry.class_label, `${path}.class_label`),
    note: asString(entry.note, `${path}.note`),
    registeredAt: asString(entry.registered_at, `${path}.registered_at`),
  };
}

export async function fetchRegisteredLearners(): Promise<RegisteredLearner[]> {
  const body = asRecord(await request("/learners"), "learners");
  return asArray(body.learners, "learners.learners").map((entry, index) =>
    toRegisteredLearner(entry, `learners.learners[${index.toString()}]`),
  );
}

export async function registerLearner(learner: {
  code: string;
  yearGroup: YearGroup;
  classLabel: string;
  note: string;
}): Promise<RegisteredLearner> {
  return toRegisteredLearner(
    await request("/learners", {
      method: "POST",
      body: JSON.stringify({
        code: learner.code,
        year_group: learner.yearGroup,
        class_label: learner.classLabel,
        note: learner.note,
      }),
    }),
    "learner",
  );
}

export async function recordAttempts(
  code: string,
  concepts: readonly ConceptOutcomes[],
): Promise<RecordAttemptsResult> {
  const body = asRecord(
    await request(`/learners/${encodeURIComponent(code)}/attempts`, {
      method: "POST",
      body: JSON.stringify({
        concepts: concepts.map((entry) => ({
          component_id: entry.componentId,
          outcomes: entry.outcomes,
        })),
      }),
    }),
    "recorded",
  );
  return {
    code: asString(body.code, "recorded.code"),
    sessionId: asString(body.session_id, "recorded.session_id"),
    recorded: asNumber(body.recorded, "recorded.recorded"),
    correct: asNumber(body.correct, "recorded.correct"),
    attempts: asArray(body.attempts, "recorded.attempts").map((item, index) => {
      const path = `recorded.attempts[${index.toString()}]`;
      const attempt = asRecord(item, path);
      return {
        componentId: asString(attempt.component_id, `${path}.component_id`),
        ordinal: asNumber(attempt.ordinal, `${path}.ordinal`),
        correct: asBoolean(attempt.correct, `${path}.correct`),
        sessionId: asString(attempt.session_id, `${path}.session_id`),
        recordedAt: asString(attempt.recorded_at, `${path}.recorded_at`),
      };
    }),
  };
}

function toMarkBounds(value: unknown, path: string): MarkBounds {
  const entry = asRecord(value, path);
  return {
    componentId: asString(entry.component_id, `${path}.component_id`),
    score: asNumber(entry.score, `${path}.score`),
    outOf: asNumber(entry.out_of, `${path}.out_of`),
    lowest: asNumber(entry.lowest, `${path}.lowest`),
    highest: asNumber(entry.highest, `${path}.highest`),
    assumed: asNumber(entry.assumed, `${path}.assumed`),
    spread: asNumber(entry.spread, `${path}.spread`),
    tooAmbiguous: asBoolean(entry.too_ambiguous, `${path}.too_ambiguous`),
  };
}

export function toRecordMarksResult(value: unknown): RecordMarksResult {
  const body = asRecord(value, "marks");
  return {
    code: asString(body.code, "marks.code"),
    sessionId: asString(body.session_id, "marks.session_id"),
    marksRecorded: asNumber(body.marks_recorded, "marks.marks_recorded"),
    attemptsDerived: asNumber(body.attempts_derived, "marks.attempts_derived"),
    banked: asBoolean(body.banked, "marks.banked"),
    bounds: asArray(body.bounds, "marks.bounds").map((item, index) =>
      toMarkBounds(item, `marks.bounds[${index.toString()}]`),
    ),
  };
}

/**
 * Record marks, or — with `dryRun` — find out what they would imply without writing.
 *
 * The dry run is what lets the screen warn a teacher that a middling mark cannot settle
 * mastery, at the moment they type it rather than after it is saved.
 */
export async function recordMarks(
  code: string,
  marks: readonly Mark[],
  options: { dryRun?: boolean } = {},
): Promise<RecordMarksResult> {
  return toRecordMarksResult(
    await request(`/learners/${encodeURIComponent(code)}/marks`, {
      method: "POST",
      body: JSON.stringify({
        marks: marks.map((mark) => ({
          component_id: mark.componentId,
          score: mark.score,
          out_of: mark.outOf,
        })),
        dry_run: options.dryRun ?? false,
      }),
    }),
  );
}

export async function fetchLearnerMarks(code: string): Promise<RecordedMark[]> {
  const body = asRecord(await request(`/learners/${encodeURIComponent(code)}/marks`), "marks");
  return asArray(body.marks, "marks.marks").map((item, index) => {
    const path = `marks.marks[${index.toString()}]`;
    const entry = asRecord(item, path);
    return {
      componentId: asString(entry.component_id, `${path}.component_id`),
      score: asNumber(entry.score, `${path}.score`),
      outOf: asNumber(entry.out_of, `${path}.out_of`),
      percentage: asNumber(entry.percentage, `${path}.percentage`),
      sessionId: asString(entry.session_id, `${path}.session_id`),
      recordedAt: asString(entry.recorded_at, `${path}.recorded_at`),
    };
  });
}

export async function fetchLearnerEvidence(code: string): Promise<LearnerEvidence> {
  const body = asRecord(
    await request(`/learners/${encodeURIComponent(code)}/evidence`),
    "evidence",
  );
  return {
    code: asString(body.code, "evidence.code"),
    totalRecorded: asNumber(body.total_recorded, "evidence.total_recorded"),
    totalUnseen: asNumber(body.total_unseen, "evidence.total_unseen"),
    concepts: asArray(body.concepts, "evidence.concepts").map((item, index) => {
      const path = `evidence.concepts[${index.toString()}]`;
      const entry = asRecord(item, path);
      return {
        componentId: asString(entry.component_id, `${path}.component_id`),
        recorded: asNumber(entry.recorded, `${path}.recorded`),
        correct: asNumber(entry.correct, `${path}.correct`),
        consumed: asNumber(entry.consumed, `${path}.consumed`),
        unseen: asNumber(entry.unseen, `${path}.unseen`),
      };
    }),
  };
}

export function toDiagnosis(value: unknown): Diagnosis {
  const body = asRecord(value, "diagnosis");
  return {
    code: asString(body.code, "diagnosis.code"),
    failedComponentId: asString(body.failed_component_id, "diagnosis.failed_component_id"),
    haltReason: asOneOf(body.halt_reason, HALT_REASONS, "diagnosis.halt_reason"),
    gapComponentId: asNullableString(body.gap_component_id, "diagnosis.gap_component_id"),
    threshold: asNumber(body.threshold, "diagnosis.threshold"),
    visited: asNumber(body.visited, "diagnosis.visited"),
    probesServed: asNumber(body.probes_served, "diagnosis.probes_served"),
    budgetExhausted: asBoolean(body.budget_exhausted, "diagnosis.budget_exhausted"),
    weakVerdicts: asNumber(body.weak_verdicts, "diagnosis.weak_verdicts"),
    gapIsWeak: asBoolean(body.gap_is_weak, "diagnosis.gap_is_weak"),
    gapRestedOnEvidence: asBoolean(
      body.gap_rested_on_evidence,
      "diagnosis.gap_rested_on_evidence",
    ),
    unevidenced: asStringArray(body.unevidenced, "diagnosis.unevidenced"),
    sessionId: asString(body.session_id, "diagnosis.session_id"),
    banked: asBoolean(body.banked, "diagnosis.banked"),
    steps: asArray(body.steps, "diagnosis.steps").map((item, index) => {
      const path = `diagnosis.steps[${index.toString()}]`;
      const step = asRecord(item, path);
      return {
        componentId: asString(step.component_id, `${path}.component_id`),
        prior: asNumber(step.prior, `${path}.prior`),
        posterior: asNumber(step.posterior, `${path}.posterior`),
        mastered: asBoolean(step.mastered, `${path}.mastered`),
        probesServed: asNumber(step.probes_served, `${path}.probes_served`),
        evidence: asOneOf(step.evidence, EVIDENCE_SOURCES, `${path}.evidence`),
        discriminability: asNumber(step.discriminability, `${path}.discriminability`),
        weak: asBoolean(step.weak, `${path}.weak`),
        ranOutOfEvidence: asBoolean(step.ran_out_of_evidence, `${path}.ran_out_of_evidence`),
      };
    }),
  };
}

export async function diagnoseLearner(
  code: string,
  failedComponentId: string,
  options: { budget?: number; dryRun?: boolean } = {},
): Promise<Diagnosis> {
  return toDiagnosis(
    await request(`/learners/${encodeURIComponent(code)}/diagnose`, {
      method: "POST",
      body: JSON.stringify({
        failed_component_id: failedComponentId,
        budget: options.budget ?? 30,
        dry_run: options.dryRun ?? false,
      }),
    }),
  );
}

/**
 * Ask the model to put figures this system computed into words.
 *
 * The figures go in; none comes out. Everything already on the screen was worked out by the
 * tracer, by BKT or by an evaluation script, and stays there whether this succeeds or not.
 */
export async function fetchExplanation(
  topic: ExplanationTopic,
  facts: Readonly<Record<string, string>>,
): Promise<Explanation> {
  const body = asRecord(
    await request("/explanations", {
      method: "POST",
      body: JSON.stringify({ topic, facts }),
    }),
    "explanation",
  );
  return {
    text: asString(body.text, "explanation.text"),
    model: asString(body.model, "explanation.model"),
    generatedAt: asString(body.generated_at, "explanation.generated_at"),
    topic: asString(body.topic, "explanation.topic"),
  };
}

export async function createTrace(studentId: string, failedComponentId: string): Promise<Trace> {
  return toTrace(
    await request("/traces", {
      method: "POST",
      body: JSON.stringify({
        student_id: studentId,
        failed_component_id: failedComponentId,
      }),
    }),
  );
}
