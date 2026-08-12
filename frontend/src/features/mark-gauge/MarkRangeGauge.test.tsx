import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { MarkRangeGauge } from "./MarkRangeGauge";

describe("MarkRangeGauge", () => {
  it("says in words what the picture shows, for a reader who cannot see it", () => {
    render(<MarkRangeGauge lowest={0.163} highest={0.902} assumed={0.29} threshold={0.95} />);

    expect(
      screen.getByRole("img", {
        name: /consistent with a mastery estimate from 16% to 90%/i,
      }),
    ).toBeInTheDocument();
  });

  it("states plainly when the range crosses the line the decision is made on", () => {
    render(<MarkRangeGauge lowest={0.4} highest={0.99} assumed={0.7} threshold={0.95} />);

    expect(screen.getByText(/cannot say whether they have learned it/i)).toBeInTheDocument();
  });

  it("does not claim a wide range below the line places the learner usefully", () => {
    /**
     * The real case that exposed this: 3 of 8 spans 12% to 94%. It never reaches the
     * threshold, so the learner is certainly not there yet — but the range is far too wide to
     * say how close they are. An earlier version reported only whether the line was crossed
     * and captioned this "enough to place the learner", directly beneath a chip reading
     * "Cannot settle it".
     */
    render(<MarkRangeGauge lowest={0.116} highest={0.938} assumed={0.472} threshold={0.95} />);

    expect(screen.getByText(/too wide to say how close they are/i)).toBeInTheDocument();
    expect(screen.queryByText(/they have not learned it yet/i)).not.toBeInTheDocument();
  });

  it("is confident when the range is narrow and above the line", () => {
    render(<MarkRangeGauge lowest={0.997} highest={0.998} assumed={0.997} threshold={0.95} />);

    expect(screen.getByText(/they have learned it/i)).toBeInTheDocument();
  });

  it("is confident when the range is narrow and below the line", () => {
    render(<MarkRangeGauge lowest={0.1} highest={0.18} assumed={0.14} threshold={0.95} />);

    expect(screen.getByText(/they have not learned it yet/i)).toBeInTheDocument();
  });

  it("labels both ends of the range, not just the reading that will be used", () => {
    render(<MarkRangeGauge lowest={0.116} highest={0.938} assumed={0.472} threshold={0.95} />);

    expect(screen.getByText("12%")).toBeInTheDocument();
    expect(screen.getByText("94%")).toBeInTheDocument();
  });

  it("names the threshold rather than drawing an unexplained line", () => {
    render(<MarkRangeGauge lowest={0.2} highest={0.9} assumed={0.5} threshold={0.95} />);

    expect(screen.getByText("counts as learned")).toBeInTheDocument();
  });
});
