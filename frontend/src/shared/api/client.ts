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
  Candidate,
  ComponentHistory,
  EvidenceSource,
  LearnerJourney,
  LearnerSummary,
  MasteryState,
  PrerequisiteEdge,
  PrerequisiteGraph,
  Provenance,
  Review,
  StudentMastery,
  Trace,
  TraceStep,
  Verdict,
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
