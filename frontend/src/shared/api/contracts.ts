/**
 * The shapes the backend actually returns.
 *
 * Hand-written rather than generated from the OpenAPI document. The surface is four
 * endpoints, a generator would add a build step and a large amount of code nobody reads, and
 * writing them out means the client states its expectations explicitly — which `client.ts`
 * then checks against the actual response rather than assuming.
 */

export type EvidenceSource = "fitted" | "pooled" | "none";

export interface GraphStatistics {
  readonly components: number;
  readonly edges: number;
  readonly roots: number;
  readonly leaves: number;
  readonly isolated: number;
  readonly maxDepth: number;
}

export interface PrerequisiteEdge {
  readonly prerequisiteId: string;
  readonly dependentId: string;
}

export interface PrerequisiteGraph {
  readonly statistics: GraphStatistics;
  readonly componentIds: readonly string[];
  readonly edges: readonly PrerequisiteEdge[];
}

export interface TraceStep {
  readonly componentId: string;
  readonly depth: number;
  readonly posterior: number;
  readonly evidence: EvidenceSource;
  readonly mastered: boolean;
  /** P(correct | mastered) minus P(correct | not mastered) at this component. */
  readonly discriminability: number;
  /** True when the parameters can barely tell mastery from guessing. */
  readonly weak: boolean;
}

export interface Trace {
  readonly studentId: string;
  readonly failedComponentId: string;
  readonly haltReason: "gap_found" | "all_mastered";
  readonly gapComponentId: string | null;
  readonly threshold: number;
  readonly visited: number;
  readonly weakVerdicts: number;
  readonly gapIsWeak: boolean;
  readonly steps: readonly TraceStep[];
}

export interface MasteryState {
  readonly componentId: string;
  readonly posterior: number;
  readonly mastered: boolean;
  readonly probesServed: number;
  readonly evidence: EvidenceSource;
  readonly confirmedAt: string;
}

export interface StudentMastery {
  readonly studentId: string;
  /**
   * Only components this learner has actually been probed at. Anything absent has no
   * learner-specific evidence and must be rendered as unassessed rather than given a colour.
   */
  readonly assessed: readonly MasteryState[];
}
