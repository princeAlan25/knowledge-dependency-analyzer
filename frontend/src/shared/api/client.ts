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
  EvidenceSource,
  MasteryState,
  PrerequisiteEdge,
  PrerequisiteGraph,
  StudentMastery,
  Trace,
  TraceStep,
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

export async function fetchGraph(): Promise<PrerequisiteGraph> {
  return toGraph(await request("/graph"));
}

export async function fetchStudentMastery(studentId: string): Promise<StudentMastery> {
  return toStudentMastery(await request(`/students/${encodeURIComponent(studentId)}/mastery`));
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
