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

/**
 * The learner register, and the evidence a teacher records against it.
 *
 * A registered learner carries no personal data: a code the teacher assigned, a year group and
 * a class label. The mapping from code to child stays in the teacher's own register, which is
 * data minimisation under Law No. 058/2021 built in rather than bolted on.
 */
export type YearGroup = "S1" | "S2" | "S3";

export interface RegisteredLearner {
  readonly code: string;
  readonly yearGroup: YearGroup;
  readonly classLabel: string;
  readonly note: string;
  readonly registeredAt: string;
}

/** One concept and what the learner did at it, in the order it happened. */
export interface ConceptOutcomes {
  readonly componentId: string;
  readonly outcomes: readonly boolean[];
}

export interface RecordedAttempt {
  readonly componentId: string;
  readonly ordinal: number;
  readonly correct: boolean;
  readonly sessionId: string;
  readonly recordedAt: string;
}

export interface RecordAttemptsResult {
  readonly code: string;
  readonly sessionId: string;
  readonly recorded: number;
  readonly correct: number;
  readonly attempts: readonly RecordedAttempt[];
}

/**
 * What a language model may be asked to explain. A closed set, matching the backend.
 *
 * Closed rather than free text because the endpoint puts words to a gateway: an open topic
 * would turn "explain this figure" into a general chat surface on the project's credentials.
 */
export type ExplanationTopic =
  | "trace_step"
  | "gap"
  | "mark_bounds"
  | "evaluation_metric"
  | "glossary_term"
  | "learner_trend";

/**
 * One short explanation, and who wrote it.
 *
 * The model is always named. A paragraph beside a measured figure with no attribution reads as
 * though the system asserted it, and the difference between what this project computed and
 * what a model said about it is the difference the thesis turns on.
 */
export interface Explanation {
  readonly text: string;
  readonly model: string;
  readonly generatedAt: string;
  readonly topic: string;
}

/** A score out of a total, at one concept, as the teacher wrote it. */
export interface Mark {
  readonly componentId: string;
  readonly score: number;
  readonly outOf: number;
}

export interface RecordedMark extends Mark {
  readonly percentage: number;
  readonly sessionId: string;
  readonly recordedAt: string;
}

/**
 * What a mark could mean, and what the system will take it to mean.
 *
 * A mark records how many answers were right, never the order. BKT weighs later answers more
 * heavily than earlier ones, so the same mark can imply very different estimates — on this
 * system's mean fitted parameters, 5 out of 10 spans 0.18 to 0.98.
 */
export interface MarkBounds {
  readonly componentId: string;
  readonly score: number;
  readonly outOf: number;
  /** If every right answer came first. */
  readonly lowest: number;
  /** If every right answer came last. */
  readonly highest: number;
  /** What the system will use: right answers spread evenly through the set. */
  readonly assumed: number;
  readonly spread: number;
  /** The order matters more than the mark does. Ask for the order instead. */
  readonly tooAmbiguous: boolean;
}

export interface RecordMarksResult {
  readonly code: string;
  readonly sessionId: string;
  readonly marksRecorded: number;
  readonly attemptsDerived: number;
  readonly banked: boolean;
  readonly bounds: readonly MarkBounds[];
}

export interface ConceptEvidence {
  readonly componentId: string;
  readonly recorded: number;
  readonly correct: number;
  /** Attempts an earlier diagnosis already used. They are not offered to a later one. */
  readonly consumed: number;
  readonly unseen: number;
}

export interface LearnerEvidence {
  readonly code: string;
  readonly totalRecorded: number;
  readonly totalUnseen: number;
  readonly concepts: readonly ConceptEvidence[];
}

export interface ConceptVerdict {
  readonly componentId: string;
  readonly prior: number;
  readonly posterior: number;
  readonly mastered: boolean;
  readonly probesServed: number;
  readonly evidence: EvidenceSource;
  readonly discriminability: number;
  readonly weak: boolean;
  /** Nothing was left to ask here. Not the same as failing it. */
  readonly ranOutOfEvidence: boolean;
}

export interface Diagnosis {
  readonly code: string;
  readonly failedComponentId: string;
  readonly haltReason: string;
  readonly gapComponentId: string | null;
  readonly threshold: number;
  readonly visited: number;
  readonly probesServed: number;
  readonly budgetExhausted: boolean;
  readonly weakVerdicts: number;
  readonly gapIsWeak: boolean;
  /**
   * False when nothing was recorded at the named gap, so its number is the population prior
   * rather than a measurement of this learner. The difference between a finding and a guess.
   */
  readonly gapRestedOnEvidence: boolean;
  readonly unevidenced: readonly string[];
  readonly sessionId: string;
  readonly banked: boolean;
  readonly steps: readonly ConceptVerdict[];
}

/**
 * Evaluation results, read back from the artifacts the scripts under `evaluation/` write.
 *
 * Deliberately close to the artifact format. These are the numbers that go into the thesis,
 * and a contract that summarised them would make this screen a second, lossier record of a
 * run. Every field below exists in a file on disk.
 */
export interface DatasetProvenance {
  readonly name: string;
  readonly rows: number;
  readonly problemLogSha256: string;
  readonly reducedParquetSha256: string;
  readonly reducedByCommit: string;
}

export interface RunProvenance {
  readonly artifact: string;
  readonly study: string;
  readonly commit: string;
  /** False when the commit ends -dirty: the code that ran is not the code that commit holds. */
  readonly reproducible: boolean;
  readonly seed: number;
  readonly startedUtc: string;
  readonly durationSeconds: number;
  readonly dataset: DatasetProvenance;
}

export interface PredictiveMetrics {
  readonly weightedComponentAuc: number;
  readonly meanComponentAuc: number;
  readonly medianComponentAuc: number;
  readonly pooledAuc: number;
  readonly rmse: number;
  readonly componentsScored: number;
  readonly componentsSkipped: number;
  readonly predictions: number;
}

export interface Preprocessing {
  readonly splitUnit: string;
  readonly heldoutFraction: number;
  readonly minimumStudents: number;
  readonly minimumSequence: number;
  readonly numFits: number;
  readonly componentsInLog: number;
  readonly componentsFittable: number;
  readonly componentsTargeted: number;
}

export interface ComponentAccuracy {
  readonly component: string;
  readonly auc: number;
  readonly rmse: number;
  readonly predictions: number;
  readonly testStudents: number;
  readonly trainStudents: number;
  readonly guesses: number;
  readonly slips: number;
  readonly prior: number;
  readonly learns: number;
}

export interface PredictiveAccuracyRun {
  readonly provenance: RunProvenance;
  readonly partial: boolean;
  readonly metrics: PredictiveMetrics;
  readonly preprocessing: Preprocessing;
  readonly perComponent: readonly ComponentAccuracy[];
}

export interface GapParameters {
  readonly n: number;
  readonly guesses: number;
  readonly slips: number;
  readonly prior: number;
  readonly learns: number;
}

export interface BudgetPoint {
  readonly budget: number;
  readonly trials: number;
  readonly exact: number;
  readonly exactRate: number;
  readonly exactRateLow: number;
  readonly exactRateHigh: number;
  readonly meanProbes: number;
  readonly medianProbes: number;
  readonly meanVisited: number;
  readonly budgetExhausted: number;
  readonly fittedTrials: number;
  readonly fittedExact: number;
  readonly pooledTrials: number;
  readonly pooledExact: number;
  /** Null where the run did not record it. Never zero-filled: a zero would read as measured. */
  readonly verdicts: Readonly<Record<string, number>> | null;
  readonly gapParametersByVerdict: Readonly<Record<string, GapParameters>> | null;
}

export interface ThresholdSweep {
  readonly threshold: number;
  readonly perBudget: readonly BudgetPoint[];
}

export interface GapLocalisationConfiguration {
  readonly learnersRequested: number;
  readonly learnersSimulated: number;
  readonly thresholds: readonly number[];
  readonly budgets: readonly number[];
  readonly referenceThreshold: number;
  readonly probesPerComponent: number;
  readonly responsesPerComponent: number;
  readonly minimumEstimableAncestors: number;
  readonly componentsInGraph: number;
  readonly edgesInGraph: number;
  readonly candidateFailedComponents: number;
  readonly parametersFitted: number;
  readonly parametersPooled: number;
}

export interface GapLocalisationRun {
  readonly provenance: RunProvenance;
  readonly configuration: GapLocalisationConfiguration;
  readonly perThreshold: readonly ThresholdSweep[];
}

export interface NotMeasured {
  readonly study: string;
  readonly reason: string;
}

export interface UnreadableArtifact {
  readonly artifact: string;
  readonly reason: string;
}

export interface EvaluationResults {
  readonly predictiveAccuracy: readonly PredictiveAccuracyRun[];
  readonly gapLocalisation: readonly GapLocalisationRun[];
  readonly notMeasured: readonly NotMeasured[];
  readonly unreadable: readonly UnreadableArtifact[];
}
