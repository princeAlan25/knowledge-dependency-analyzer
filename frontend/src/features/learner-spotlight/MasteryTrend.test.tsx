import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { LearnerJourney } from "@shared/api/contracts";

import { MasteryTrend } from "./MasteryTrend";

function assessment(sessionId: string, prior: number, posterior: number) {
  return {
    prior,
    posterior,
    mastered: posterior >= 0.95,
    probesServed: 3,
    evidence: "fitted" as const,
    sessionId,
    observedAt: "2026-08-07T10:00:00Z",
  };
}

function journey(overrides: Partial<LearnerJourney> = {}): LearnerJourney {
  return {
    studentId: "RP-S1-001",
    componentsAssessed: 1,
    componentsMastered: 0,
    totalProbes: 3,
    firstSeen: "2026-08-01T10:00:00Z",
    lastSeen: "2026-08-07T10:00:00Z",
    bankedComponents: 1,
    sessions: [
      { sessionId: "s1", startedAt: "2026-08-01T10:00:00Z", components: 1, probesServed: 3, mastered: 0 },
    ],
    areas: [
      {
        area: "algebra",
        assessed: 1,
        mastered: 0,
        topics: [
          {
            topic: "radicals",
            assessed: 1,
            mastered: 0,
            components: [
              {
                componentId: "simplifying_radicals",
                mastered: false,
                sessions: 1,
                totalProbes: 3,
                firstSeen: "2026-08-01T10:00:00Z",
                assessments: [assessment("s1", 0.3, 0.62)],
              },
            ],
          },
        ],
      },
    ],
    ...overrides,
  };
}

describe("MasteryTrend", () => {
  it("says there is nothing to plot rather than drawing an empty chart", () => {
    render(
      <MasteryTrend journey={journey({ sessions: [], areas: [] })} threshold={0.95} />,
    );

    expect(screen.getByText(/No sessions recorded yet/i)).toBeInTheDocument();
  });

  it("refuses to call one session a trend", () => {
    render(<MasteryTrend journey={journey()} threshold={0.95} />);

    expect(screen.getByText(/One session so far/i)).toBeInTheDocument();
  });

  it("stops saying that once there is something to compare", () => {
    const twoSessions = journey({
      sessions: [
        { sessionId: "s1", startedAt: "2026-08-01T10:00:00Z", components: 1, probesServed: 3, mastered: 0 },
        { sessionId: "s2", startedAt: "2026-08-07T10:00:00Z", components: 1, probesServed: 4, mastered: 1 },
      ],
    });

    render(<MasteryTrend journey={twoSessions} threshold={0.95} />);

    expect(screen.queryByText(/One session so far/i)).not.toBeInTheDocument();
  });

  it("names the threshold rather than drawing an unexplained line", () => {
    render(<MasteryTrend journey={journey()} threshold={0.95} />);

    expect(screen.getByText("counts as learned")).toBeInTheDocument();
    expect(screen.getByText("above 95%")).toBeInTheDocument();
  });

  it("distinguishes the average from the individual concepts behind it", () => {
    render(<MasteryTrend journey={journey()} threshold={0.95} />);

    expect(screen.getByText(/average across concepts/i)).toBeInTheDocument();
    expect(screen.getByText(/one concept/i)).toBeInTheDocument();
  });

  it("describes itself for a reader who cannot see the plot", () => {
    render(<MasteryTrend journey={journey()} threshold={0.95} />);

    expect(
      screen.getByRole("img", { name: /Estimated mastery across 1 session, against a threshold of 95/i }),
    ).toBeInTheDocument();
  });
});
