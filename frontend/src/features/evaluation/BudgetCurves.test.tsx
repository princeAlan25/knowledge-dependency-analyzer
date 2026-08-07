import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { BudgetPoint, ThresholdSweep } from "@shared/api/contracts";

function budgetPoint(budget: number, exact: number): BudgetPoint {
  return {
    budget,
    trials: 200,
    exact,
    exactRate: exact / 200,
    exactRateLow: Math.max(0, exact / 200 - 0.02),
    exactRateHigh: exact / 200 + 0.03,
    meanProbes: budget * 0.6,
    medianProbes: budget * 0.5,
    meanVisited: 8.3,
    budgetExhausted: 100,
    fittedTrials: 154,
    fittedExact: exact - 1,
    pooledTrials: 46,
    pooledExact: 1,
    verdicts: null,
    gapParametersByVerdict: null,
  };
}

function sweep(threshold: number): ThresholdSweep {
  return { threshold, perBudget: [budgetPoint(20, 2), budgetPoint(160, 16)] };
}

import { BudgetCurves } from "./BudgetCurves";

describe("BudgetCurves", () => {
  it("draws one panel per threshold, so no series depends on colour to be identified", () => {
    render(<BudgetCurves sweeps={[sweep(0.8), sweep(0.95)]} referenceThreshold={0.95} />);

    expect(screen.getAllByRole("img")).toHaveLength(2);
  });

  it("names each panel by what the threshold means, not by its number alone", () => {
    render(<BudgetCurves sweeps={[sweep(0.95)]} referenceThreshold={0.95} />);

    expect(screen.getByText("counts as learned above 95%")).toBeInTheDocument();
  });

  it("marks which threshold the system actually ships with", () => {
    render(<BudgetCurves sweeps={[sweep(0.8), sweep(0.95)]} referenceThreshold={0.95} />);

    expect(screen.getByText("the setting the system ships")).toBeInTheDocument();
  });

  it("labels the end of each curve, since that is the number a reader takes away", () => {
    render(<BudgetCurves sweeps={[sweep(0.95)]} referenceThreshold={0.95} />);

    expect(screen.getByText("8.0%")).toBeInTheDocument();
  });

  it("says so when a run recorded no thresholds", () => {
    render(<BudgetCurves sweeps={[]} referenceThreshold={0.95} />);

    expect(screen.getByText(/recorded no thresholds/i)).toBeInTheDocument();
  });
});
