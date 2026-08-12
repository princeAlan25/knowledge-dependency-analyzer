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

    expect(screen.queryByText(/barely better than a guess/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/cannot settle/i)).not.toBeInTheDocument();
  });

  it("says what the percentage is a percentage of", () => {
    /** "20%" on its own left the reader to supply the noun. */
    render(<GapReport trace={trace()} />);

    expect(screen.getByText("20%")).toBeInTheDocument();
    expect(screen.getAllByText(/likely to have learned it/i)).toHaveLength(2);
  });

  it("says what a weak verdict means instead of printing its symbol", () => {
    /**
     * `d=0.42` was on screen before: the discriminability figure from the BKT literature, and
     * nothing at all to a teacher. The number stays reachable in the title; the row says what
     * it implies.
     */
    render(<GapReport trace={trace({ steps: [step("top", 0.2, true)] })} />);

    expect(screen.queryByText(/d=0\.42/)).not.toBeInTheDocument();
    expect(screen.getByText(/only partly separate having learned it from guessing/i)).toBeInTheDocument();
  });

  it("puts the discriminability figure in reach without putting it on the page", () => {
    render(<GapReport trace={trace({ steps: [step("top", 0.2, true)] })} />);

    expect(
      screen.getByTitle(/42 percentage points more likely to answer correctly/i),
    ).toBeInTheDocument();
  });

  it("is blunter when the questions barely separate knowing from guessing at all", () => {
    const barely = { ...step("top", 0.2, true), discriminability: 0.2 };

    render(<GapReport trace={trace({ steps: [barely] })} />);

    expect(screen.getByText(/barely better than a guess/i)).toBeInTheDocument();
  });

  it("states the threshold in the terms the rest of the screen uses", () => {
    render(<GapReport trace={trace()} />);

    expect(screen.getByText(/counts as learned above 95%/i)).toBeInTheDocument();
  });

  it("says plainly whether the learner knows each concept", () => {
    render(<GapReport trace={trace({ steps: [step("top", 0.99), step("base", 0.1)] })} />);

    expect(screen.getByText("they know it")).toBeInTheDocument();
    expect(screen.getByText("not learned yet")).toBeInTheDocument();
  });

  it("explains pooled evidence rather than labelling it 'average data'", () => {
    const pooled: TraceStep = { ...step("top", 0.4), evidence: "pooled" };

    render(<GapReport trace={trace({ steps: [pooled] })} />);

    expect(screen.getByText(/too little data of its own/i)).toBeInTheDocument();
  });
});
