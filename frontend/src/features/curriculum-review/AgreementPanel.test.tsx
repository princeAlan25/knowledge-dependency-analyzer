import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Agreement } from "@shared/api/contracts";

import { AgreementPanel } from "./AgreementPanel";

const agreement = (overrides: Partial<Agreement> = {}): Agreement => ({
  subDomain: "linear_equations",
  modelExpert: [
    {
      reviewer: "dr_uwase",
      reviewed: 6,
      accepted: 4,
      rejected: 1,
      reversedCount: 1,
      proposed: 12,
      acceptanceRate: 4 / 6,
      directionErrorRate: 1 / 5,
      coverage: 0.5,
    },
  ],
  interRater: [],
  interRaterNote: null,
  ...overrides,
});

describe("AgreementPanel", () => {
  it("says nothing has been measured before anything is reviewed", () => {
    render(<AgreementPanel agreement={null} />);
    expect(screen.getByText(/once something has been reviewed/i)).toBeInTheDocument();
  });

  it("reports the acceptance rate against what was reviewed, not what was proposed", () => {
    render(<AgreementPanel agreement={agreement()} />);

    expect(screen.getByText("66.7%")).toBeInTheDocument();
    expect(screen.getByText("4 of the 6 you answered")).toBeInTheDocument();
  });

  it("shows coverage, so a partial review is not read as a whole one", () => {
    render(<AgreementPanel agreement={agreement()} />);
    expect(screen.getByText("6 of 12")).toBeInTheDocument();
  });

  it("reports wrong-direction separately from rejection", () => {
    render(<AgreementPanel agreement={agreement()} />);

    expect(screen.getByText(/wrong way round/i)).toBeInTheDocument();
    expect(screen.getByText("1 you reversed")).toBeInTheDocument();
  });

  it("explains why teacher-against-teacher is absent rather than showing zero", () => {
    render(
      <AgreementPanel
        agreement={agreement({ interRaterNote: "Not computed: one reviewer only." })}
      />,
    );

    expect(screen.getByText(/one reviewer only/i)).toBeInTheDocument();
    expect(screen.queryByText(/lucky guesses/i)).not.toBeInTheDocument();
  });

  it("shows raw agreement beside kappa, because kappa is a correction to it", () => {
    render(
      <AgreementPanel
        agreement={agreement({
          interRater: [
            {
              first: "dr_uwase",
              second: "mr_habimana",
              compared: 6,
              agreed: 5,
              rawAgreement: 5 / 6,
              kappa: 0.6,
            },
          ],
        })}
      />,
    );

    expect(screen.getByText("83.3%")).toBeInTheDocument();
    expect(screen.getByText("0.60")).toBeInTheDocument();
  });

  it("reads kappa in words, since the bare number means nothing to most readers", () => {
    render(
      <AgreementPanel
        agreement={agreement({
          interRater: [
            {
              first: "a",
              second: "b",
              compared: 10,
              agreed: 9,
              rawAgreement: 0.9,
              kappa: 0.62,
            },
          ],
        })}
      />,
    );

    expect(screen.getByText("substantial")).toBeInTheDocument();
  });

  it("calls out a kappa at or below zero rather than dressing it up", () => {
    render(
      <AgreementPanel
        agreement={agreement({
          interRater: [
            { first: "a", second: "b", compared: 10, agreed: 5, rawAgreement: 0.5, kappa: 0 },
          ],
        })}
      />,
    );

    expect(screen.getByText("no better than chance")).toBeInTheDocument();
  });
});
