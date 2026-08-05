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

const YES = /Yes, that order/i;
const REVERSE = /other way round/i;
const NEITHER = /Neither needs the other/i;

describe("EdgeCard", () => {
  it("states the claim in the words the syllabus used", () => {
    renderCard();

    expect(screen.getByText("y intercept")).toBeInTheDocument();
    expect(screen.getByText("graph of a linear function")).toBeInTheDocument();
  });

  it("asks the question a teacher can answer, not the system's own vocabulary", () => {
    renderCard();

    expect(screen.getByText(/Does a student need to learn/i)).toBeInTheDocument();
    expect(screen.getByText(/before they can learn/i)).toBeInTheDocument();
  });

  it("describes the machine's confidence in words as well as a number", () => {
    renderCard();

    // Collapsed by default, but the summary still carries the plain-language reading.
    expect(screen.getAllByText(/fairly sure/i).length).toBeGreaterThan(0);
  });

  it("keeps the provenance available rather than hidden", async () => {
    renderCard();

    await userEvent.click(screen.getByText(/Where this suggestion came from/i));

    expect(screen.getByText("synthetic-example")).toBeInTheDocument();
    expect(screen.getByText(/87%/)).toBeInTheDocument();
  });

  it("keeps the raw answer one click further away rather than hidden", async () => {
    renderCard();

    expect(screen.queryByText(/intercept first/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByText(/Where this suggestion came from/i));
    await userEvent.click(screen.getByRole("button", { name: /its exact words/i }));

    expect(screen.getByText(/intercept first/)).toBeInTheDocument();
  });

  it("says the machine's suggestion is not a fact", () => {
    renderCard();

    expect(screen.getByText(/not a fact/i)).toBeInTheDocument();
  });

  it("offers reverse as a first-class answer, not only yes and no", () => {
    renderCard();

    expect(screen.getByRole("button", { name: YES })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: REVERSE })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: NEITHER })).toBeInTheDocument();
  });

  it("reports the verdict that was chosen", async () => {
    const { onVerdict } = renderCard();

    await userEvent.click(screen.getByRole("button", { name: REVERSE }));

    expect(onVerdict).toHaveBeenCalledWith("reverse");
  });

  it("marks an existing answer so a reviewer can see what they already said", () => {
    renderCard({ verdict: "accept" });

    expect(screen.getByRole("button", { name: YES })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: NEITHER })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("refuses answers while a save is in flight", () => {
    renderCard({ busy: true });

    expect(screen.getByRole("button", { name: YES })).toBeDisabled();
  });
});
