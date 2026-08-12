import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AskModel } from "./AskModel";

function answering(body: unknown, status = 200) {
  return vi.fn().mockResolvedValue({
    ok: status < 400,
    status,
    statusText: "",
    json: () => Promise.resolve(body),
  } as unknown as Response);
}

const ANSWER = {
  text: "Teach adding fractions first; everything under it is already secure.",
  model: "mistral-small",
  generated_at: "2026-08-08T10:00:00Z",
  topic: "gap",
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("AskModel", () => {
  it("asks nothing until someone presses the button", () => {
    const fetch = answering(ANSWER);
    vi.stubGlobal("fetch", fetch);

    render(<AskModel topic="gap" facts={{ concept: "adding_fractions" }} />);

    expect(fetch).not.toHaveBeenCalled();
  });

  it("sends the figures as given rather than asking the model for them", async () => {
    const fetch = answering(ANSWER);
    vi.stubGlobal("fetch", fetch);

    render(<AskModel topic="gap" facts={{ concept: "adding_fractions", estimate: "53%" }} />);
    await userEvent.click(screen.getByRole("button"));

    await waitFor(() => {
      expect(fetch).toHaveBeenCalled();
    });
    const [, init] = fetch.mock.calls[0] as [string, RequestInit];
    // The body is always the string this component built; typing it as such keeps the lint
    // rule that guards against stringifying an object by accident.
    const sent: unknown = JSON.parse(init.body as string);

    expect(sent).toEqual({
      topic: "gap",
      facts: { concept: "adding_fractions", estimate: "53%" },
    });
  });

  it("names the model that wrote the answer", async () => {
    /**
     * The guarantee this component exists for. An unattributed paragraph beside a measured
     * figure reads as though the system asserted it.
     */
    vi.stubGlobal("fetch", answering(ANSWER));

    render(<AskModel topic="gap" facts={{ concept: "adding_fractions" }} />);
    await userEvent.click(screen.getByRole("button"));

    expect(await screen.findByText(/Written by mistral-small, not measured/i)).toBeInTheDocument();
  });

  it("says the figures are unaffected when the gateway cannot be reached", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
    );

    render(<AskModel topic="gap" facts={{ concept: "adding_fractions" }} />);
    await userEvent.click(screen.getByRole("button"));

    expect(await screen.findByText(/figures above are unaffected/i)).toBeInTheDocument();
  });

  it("surfaces the reason the server gave rather than a generic failure", async () => {
    vi.stubGlobal(
      "fetch",
      answering({ title: "explainer_unavailable", detail: "no model is configured" }, 503),
    );

    render(<AskModel topic="gap" facts={{ concept: "adding_fractions" }} />);
    await userEvent.click(screen.getByRole("button"));

    expect(await screen.findByText(/no model is configured/i)).toBeInTheDocument();
  });

  it("shows nothing at all before it is asked", () => {
    vi.stubGlobal("fetch", answering(ANSWER));

    render(<AskModel topic="gap" facts={{ concept: "adding_fractions" }} />);

    expect(screen.queryByText(/Written by/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });
});
