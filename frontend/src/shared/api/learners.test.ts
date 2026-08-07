import { describe, expect, it } from "vitest";

import { toDiagnosis, toRecordMarksResult } from "./client";
import { MalformedResponseError } from "./parse";

const MARKS_BODY = {
  code: "RP-S1-001",
  session_id: "s1",
  marks_recorded: 1,
  attempts_derived: 10,
  banked: true,
  bounds: [
    {
      component_id: "adding_fractions",
      score: 5,
      out_of: 10,
      lowest: 0.175,
      highest: 0.983,
      assumed: 0.562,
      spread: 0.808,
      too_ambiguous: true,
    },
  ],
};

describe("mark conversion", () => {
  it("carries the range a mark could mean, not only what will be used", () => {
    const bounds = toRecordMarksResult(MARKS_BODY).bounds[0]!;

    expect(bounds.lowest).toBe(0.175);
    expect(bounds.highest).toBe(0.983);
    expect(bounds.assumed).toBe(0.562);
    expect(bounds.tooAmbiguous).toBe(true);
  });

  it("reports a dry run as having written nothing", () => {
    const result = toRecordMarksResult({
      ...MARKS_BODY,
      banked: false,
      attempts_derived: 0,
      marks_recorded: 0,
    });

    expect(result.banked).toBe(false);
    expect(result.attemptsDerived).toBe(0);
  });

  it("names the missing field rather than yielding undefined", () => {
    const broken = {
      ...MARKS_BODY,
      bounds: [{ ...MARKS_BODY.bounds[0], too_ambiguous: undefined }],
    };

    expect(() => toRecordMarksResult(broken)).toThrow(MalformedResponseError);
    expect(() => toRecordMarksResult(broken)).toThrow(/too_ambiguous/);
  });
});

const DIAGNOSIS_BODY = {
  code: "RP-S1-001",
  failed_component_id: "solving_quadratics_by_factoring",
  halt_reason: "gap_found",
  gap_component_id: "combining_like_terms_1",
  threshold: 0.95,
  visited: 17,
  probes_served: 2,
  budget_exhausted: false,
  weak_verdicts: 14,
  gap_is_weak: true,
  gap_rested_on_evidence: false,
  unevidenced: ["combining_like_terms_1", "linear_equations_1"],
  session_id: "abc123",
  banked: true,
  steps: [
    {
      component_id: "combining_like_terms_1",
      prior: 0.553,
      posterior: 0.553,
      mastered: false,
      probes_served: 0,
      evidence: "fitted",
      discriminability: 0.41,
      weak: true,
      ran_out_of_evidence: true,
    },
  ],
};

describe("diagnosis conversion", () => {
  it("carries the evidence qualification through, not just the gap", () => {
    const diagnosis = toDiagnosis(DIAGNOSIS_BODY);

    expect(diagnosis.gapComponentId).toBe("combining_like_terms_1");
    expect(diagnosis.gapRestedOnEvidence).toBe(false);
    expect(diagnosis.unevidenced).toEqual(["combining_like_terms_1", "linear_equations_1"]);
  });

  it("keeps a step's zero probe count rather than treating it as a measurement", () => {
    const step = toDiagnosis(DIAGNOSIS_BODY).steps[0]!;

    expect(step.probesServed).toBe(0);
    expect(step.ranOutOfEvidence).toBe(true);
    // Prior and posterior are identical because nothing moved them. That is the signature of
    // a concept nobody recorded anything at.
    expect(step.prior).toBe(step.posterior);
  });

  it("names the missing field rather than yielding undefined", () => {
    const withoutFlag: Record<string, unknown> = { ...DIAGNOSIS_BODY };
    delete withoutFlag.gap_rested_on_evidence;

    expect(() => toDiagnosis(withoutFlag)).toThrow(MalformedResponseError);
    expect(() => toDiagnosis(withoutFlag)).toThrow(/gap_rested_on_evidence/);
  });

  it("rejects a halt reason it does not know", () => {
    expect(() => toDiagnosis({ ...DIAGNOSIS_BODY, halt_reason: "gave_up" })).toThrow(
      /one of gap_found, all_mastered/,
    );
  });

  it("reads a diagnosis whose gap was actually probed as evidenced", () => {
    const diagnosis = toDiagnosis({
      ...DIAGNOSIS_BODY,
      gap_rested_on_evidence: true,
      unevidenced: [],
    });

    expect(diagnosis.gapRestedOnEvidence).toBe(true);
    expect(diagnosis.unevidenced).toEqual([]);
  });
});
