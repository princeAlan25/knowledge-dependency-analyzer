import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Trace, TraceStep } from "@shared/api/contracts";

import { GapReport } from "./GapReport";

const step = (componentId: string, posterior: number, weak = false): TraceStep => ({
  componentId,
  depth: 0,
  posterior,
  evidence: "fitted",
  mastered: posterior >= 0.95,
  discriminability: weak ? 0.42 : 0.81,
  weak,
});

const trace = (overrides: Partial<Trace> = {}): Trace => ({
  studentId: "s1",
  failedComponentId: "top",
  haltReason: "gap_found",
  gapComponentId: "base",
  threshold: 0.95,
  visited: 2,
  weakVerdicts: 0,
  gapIsWeak: false,
  steps: [step("top", 0.2), step("base", 0.3)],
  ...overrides,
});

describe("GapReport", () => {
  it("names the gap, in the conclusion and again in the walk it came from", () => {
    render(<GapReport trace={trace()} />);

    expect(screen.getByRole("heading", { name: /Start teaching here/i })).toBeInTheDocument();
    // Twice on purpose: once as the answer, once as the step it was reached at.
    expect(screen.getAllByText("base")).toHaveLength(2);
  });

  it("says so when the walk found nothing missing", () => {
    render(<GapReport trace={trace({ gapComponentId: null, haltReason: "all_mastered" })} />);

    expect(screen.getByRole("heading", { name: /Nothing missing was found/i })).toBeInTheDocument();
  });

  it("warns loudly when the answer itself rests on evidence that cannot settle it", () => {
    render(<GapReport trace={trace({ gapIsWeak: true })} />);

    expect(screen.getByText(/cannot settle the question/i)).toBeInTheDocument();
  });

  it("distinguishes weak verdicts elsewhere from a weak answer", () => {
    render(<GapReport trace={trace({ weakVerdicts: 1, gapIsWeak: false })} />);

    expect(screen.getByText(/The answer above is not one of them/i)).toBeInTheDocument();
    expect(screen.queryByText(/cannot settle the question/i)).not.toBeInTheDocument();
  });

  it("stays quiet when every verdict holds", () => {
    render(<GapReport trace={trace()} />);

    expect(screen.queryByText(/unreliable/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/cannot settle/i)).not.toBeInTheDocument();
  });

  it("shows each visited concept's confidence as a percentage", () => {
    render(<GapReport trace={trace()} />);

    expect(screen.getByText("20%")).toBeInTheDocument();
    expect(screen.getByText("30%")).toBeInTheDocument();
  });

  it("keeps the discriminability number on the page rather than only in a tooltip", () => {
    render(<GapReport trace={trace({ steps: [step("top", 0.2, true)] })} />);

    expect(screen.getByText(/d=0\.42/)).toBeInTheDocument();
  });

  it("states the threshold the verdicts were taken against", () => {
    render(<GapReport trace={trace()} />);

    expect(screen.getByText(/threshold 0\.95/i)).toBeInTheDocument();
  });

  it("says plainly whether the learner knows each concept", () => {
    render(<GapReport trace={trace({ steps: [step("top", 0.99), step("base", 0.1)] })} />);

    expect(screen.getByText("knows it")).toBeInTheDocument();
    expect(screen.getByText("does not")).toBeInTheDocument();
  });
});
