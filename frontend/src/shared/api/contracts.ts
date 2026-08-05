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

export type Verdict = "accept" | "reject" | "reverse";

export interface Provenance {
  readonly model: string;
  readonly promptVersion: string;
  readonly temperature: number;
  readonly requestedAt: string;
  /** What the model actually returned. Shown so a hedged answer is not mistaken for a firm one. */
  readonly rawResponse: string;
}

export interface CandidateEdge {
  readonly prerequisiteId: string;
  readonly dependentId: string;
  readonly relation: string;
  readonly confidence: number;
  readonly provenance: Provenance;
}

export interface RemovedCandidateEdge {
  readonly prerequisiteId: string;
  readonly dependentId: string;
  readonly reason: string;
  readonly detail: string;
  readonly confidence: number;
}

export interface CurriculumConcept {
  readonly conceptId: string;
  /** The name as written in the syllabus, which is what the lecturer reads. */
  readonly displayName: string;
}

export interface Candidate {
  readonly subDomain: string;
  readonly source: string;
  readonly concepts: readonly CurriculumConcept[];
  readonly edges: readonly CandidateEdge[];
  /** What refinement cut before the lecturer saw it, and why. */
  readonly removed: readonly RemovedCandidateEdge[];
}

export interface Review {
  readonly reviewer: string;
  readonly prerequisiteId: string;
  readonly dependentId: string;
  readonly verdict: Verdict;
  readonly note: string;
  readonly reviewedAt: string;
}

export interface ModelExpertAgreement {
  readonly reviewer: string;
  readonly reviewed: number;
  readonly accepted: number;
  readonly rejected: number;
  readonly reversedCount: number;
  readonly proposed: number;
  readonly acceptanceRate: number;
  readonly directionErrorRate: number;
  readonly coverage: number;
}

export interface InterRaterAgreement {
  readonly first: string;
  readonly second: string;
  readonly compared: number;
  readonly agreed: number;
  readonly rawAgreement: number;
  readonly kappa: number;
}

export interface Agreement {
  readonly subDomain: string;
  readonly modelExpert: readonly ModelExpertAgreement[];
  readonly interRater: readonly InterRaterAgreement[];
  /** Present when inter-rater agreement could not be computed, saying why. */
  readonly interRaterNote: string | null;
}

export interface Assessment {
  readonly prior: number;
  readonly posterior: number;
  readonly mastered: boolean;
  readonly probesServed: number;
  readonly evidence: EvidenceSource;
  readonly sessionId: string;
  readonly observedAt: string;
}

export interface ComponentHistory {
  readonly componentId: string;
  readonly mastered: boolean;
  readonly sessions: number;
  readonly totalProbes: number;
  readonly firstSeen: string;
  readonly assessments: readonly Assessment[];
}

export interface TopicHistory {
  readonly topic: string;
  readonly assessed: number;
  readonly mastered: number;
  readonly components: readonly ComponentHistory[];
}

export interface AreaHistory {
  readonly area: string;
  readonly assessed: number;
  readonly mastered: number;
  readonly topics: readonly TopicHistory[];
}

export interface SessionSummary {
  readonly sessionId: string;
  readonly startedAt: string;
  readonly components: number;
  readonly probesServed: number;
  readonly mastered: number;
}

export interface LearnerJourney {
  readonly studentId: string;
  readonly componentsAssessed: number;
  readonly componentsMastered: number;
  readonly totalProbes: number;
  readonly firstSeen: string | null;
  readonly lastSeen: string | null;
  /**
   * Entries in the concept bank. May exceed the components with recorded history, because
   * history is kept only from the point the assessment log shipped — the screen says so
   * rather than implying a learner with entries and no history did nothing.
   */
  readonly bankedComponents: number;
  readonly areas: readonly AreaHistory[];
  readonly sessions: readonly SessionSummary[];
}

export interface LearnerSummary {
  readonly studentId: string;
  readonly componentsAssessed: number;
  readonly componentsMastered: number;
  readonly sessions: number;
  readonly lastSeen: string | null;
}

export interface StudentMastery {
  readonly studentId: string;
  /**
   * Only components this learner has actually been probed at. Anything absent has no
   * learner-specific evidence and must be rendered as unassessed rather than given a colour.
   */
  readonly assessed: readonly MasteryState[];
}
