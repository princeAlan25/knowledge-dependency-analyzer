import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { CandidateEdge } from "@shared/api/contracts";

import { EdgeCard } from "./EdgeCard";

const edge: CandidateEdge = {
  prerequisiteId: "y_intercept",
  dependentId: "graph_of_a_linear_function",
  relation: "prerequisite",
  confidence: 0.87,
  provenance: {
    model: "synthetic-example",
    promptVersion: "v1",
    temperature: 0.2,
    requestedAt: "2026-08-02T00:00:00Z",
    rawResponse: '{"relation": "prerequisite", "confidence": 0.87, "why": "intercept first"}',
  },
};

const names: Record<string, string> = {
  y_intercept: "y intercept",
  graph_of_a_linear_function: "graph of a linear function",
};

function renderCard(overrides: Partial<React.ComponentProps<typeof EdgeCard>> = {}) {
  const onVerdict = vi.fn();
  const onNote = vi.fn();
  render(
    <EdgeCard
      edge={edge}
      nameOf={(id) => names[id] ?? id}
      verdict={null}
      note=""
      busy={false}
      onVerdict={onVerdict}
      onNote={onNote}
      {...overrides}
    />,
  );
  return { onVerdict, onNote };
}

describe("EdgeCard", () => {
  it("states the claim in the words the syllabus used", () => {
    renderCard();

    expect(screen.getByText("y intercept")).toBeInTheDocument();
    expect(screen.getByText("graph of a linear function")).toBeInTheDocument();
  });

  it("shows the confidence and the model without being asked", () => {
    renderCard();

    expect(screen.getByText("0.87")).toBeInTheDocument();
    expect(screen.getByText("synthetic-example")).toBeInTheDocument();
  });

  it("keeps the raw answer one click away rather than hidden", async () => {
    renderCard();

    expect(screen.queryByText(/intercept first/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /what the model actually returned/i }));

    expect(screen.getByText(/intercept first/)).toBeInTheDocument();
  });

  it("offers reverse as a first-class verdict, not only accept and reject", () => {
    renderCard();

    expect(screen.getByRole("button", { name: "Accept" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reverse" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reject" })).toBeInTheDocument();
  });

  it("reports the verdict that was chosen", async () => {
    const { onVerdict } = renderCard();

    await userEvent.click(screen.getByRole("button", { name: "Reverse" }));

    expect(onVerdict).toHaveBeenCalledWith("reverse");
  });

  it("marks an existing verdict so a reviewer can see what they already said", () => {
    renderCard({ verdict: "accept" });

    expect(screen.getByRole("button", { name: "Accept" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: "Reject" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("refuses verdicts while a save is in flight", () => {
    renderCard({ busy: true });

    expect(screen.getByRole("button", { name: "Accept" })).toBeDisabled();
  });
});
