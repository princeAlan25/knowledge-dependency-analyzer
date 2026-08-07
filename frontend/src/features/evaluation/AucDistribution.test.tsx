import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { ComponentAccuracy } from "@shared/api/contracts";

import { AucDistribution } from "./AucDistribution";

function component(auc: number, name: string): ComponentAccuracy {
  return {
    component: name,
    auc,
    rmse: 0.3,
    predictions: 1000,
    testStudents: 100,
    trainStudents: 400,
    guesses: 0.3,
    slips: 0.1,
    prior: 0.5,
    learns: 0.2,
  };
}

describe("AucDistribution", () => {
  it("labels the quoted figure on the chart, so it is read against the spread", () => {
    render(
      <AucDistribution components={[component(0.68, "a"), component(0.72, "b")]} headline={0.664} />,
    );

    expect(screen.getByText("the figure quoted: 0.664")).toBeInTheDocument();
  });

  it("says explicitly when nothing falls below chance", () => {
    render(<AucDistribution components={[component(0.68, "a")]} headline={0.68} />);

    expect(screen.getByText(/No concept scored below 0.50/)).toBeInTheDocument();
  });

  it("counts anything below chance rather than dropping it off the axis silently", () => {
    render(
      <AucDistribution
        components={[component(0.42, "weak"), component(0.68, "ok")]}
        headline={0.55}
      />,
    );

    expect(screen.getByText(/1 concepts scored below 0.50 and fall outside this axis/)).toBeInTheDocument();
  });

  it("describes itself for a reader who cannot see the plot", () => {
    render(<AucDistribution components={[component(0.68, "a")]} headline={0.68} />);

    expect(
      screen.getByRole("img", { name: /Distribution of held-out AUC across 1 knowledge components/ }),
    ).toBeInTheDocument();
  });
});
