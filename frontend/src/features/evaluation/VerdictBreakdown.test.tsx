import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { BudgetPoint } from "@shared/api/contracts";

import { VerdictBreakdown } from "./VerdictBreakdown";

const point = (overrides: Partial<BudgetPoint> = {}): BudgetPoint => ({
  budget: 320,
  trials: 200,
  exact: 16,
  exactRate: 0.08,
  exactRateLow: 0.05,
  exactRateHigh: 0.127,
  meanProbes: 30.2,
  medianProbes: 25,
  meanVisited: 9.1,
  budgetExhausted: 120,
  fittedTrials: 154,
  fittedExact: 13,
  pooledTrials: 46,
  pooledExact: 3,
  verdicts: {
    exact: 16,
    later_than_gap: 140,
    earlier_than_gap: 0,
    no_gap_named: 41,
    off_path: 3,
  },
  gapParametersByVerdict: null,
  ...overrides,
});

describe("VerdictBreakdown", () => {
  it("names each outcome in plain language rather than the artifact's keys", () => {
    render(<VerdictBreakdown point={point()} />);

    expect(screen.getByText("Stopped too late")).toBeInTheDocument();
    expect(screen.getByText("Named nothing")).toBeInTheDocument();
    expect(screen.queryByText("later_than_gap")).not.toBeInTheDocument();
  });

  it("shows counts against the total, not only a bar", () => {
    render(<VerdictBreakdown point={point()} />);

    expect(screen.getByText("140")).toBeInTheDocument();
    expect(screen.getAllByText(/of 200/).length).toBeGreaterThan(0);
  });

  it("keeps an outcome that happened zero times, because absent reads as not measured", () => {
    render(<VerdictBreakdown point={point()} />);
    expect(screen.getByText("Stopped too early")).toBeInTheDocument();
  });

  it("says the breakdown is absent rather than rendering zeroes", () => {
    render(<VerdictBreakdown point={point({ verdicts: null })} />);

    expect(screen.getByText(/did not record what happened/i)).toBeInTheDocument();
    expect(screen.queryByText("Stopped too late")).not.toBeInTheDocument();
  });

  it("shows the guess rate behind each outcome when the run recorded it", () => {
    render(
      <VerdictBreakdown
        point={point({
          gapParametersByVerdict: {
            exact: { n: 16, guesses: 0.36, slips: 0.11, prior: 0.51, learns: 0.1 },
            later_than_gap: { n: 140, guesses: 0.44, slips: 0.11, prior: 0.62, learns: 0.13 },
          },
        })}
      />,
    );

    expect(screen.getByText("0.36")).toBeInTheDocument();
    expect(screen.getByText("0.44")).toBeInTheDocument();
    expect(screen.getByText(/how often a learner who does not know a concept/i)).toBeInTheDocument();
  });

  it("omits the guess-rate reading when no run recorded the parameters", () => {
    render(<VerdictBreakdown point={point()} />);
    expect(screen.queryByText(/how often a learner who does not know a concept/i)).not.toBeInTheDocument();
  });
});
