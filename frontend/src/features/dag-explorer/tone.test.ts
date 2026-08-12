import { describe, expect, it } from "vitest";

import type { ComponentState } from "@entities/mastery-state/model";

import { HATCH, paint, toneOf } from "./tone";

function assessed(posterior: number, weak = false): ComponentState {
  return {
    kind: "assessed",
    posterior,
    mastered: posterior >= 0.95,
    weak,
    source: "trace",
  };
}

const unassessed: ComponentState = { kind: "unassessed" };

describe("toneOf", () => {
  it("puts a learner who knows almost nothing on the first step", () => {
    expect(toneOf(assessed(0.02))).toBe("--node-1");
  });

  it("puts a learner past the threshold on the last step", () => {
    expect(toneOf(assessed(0.97))).toBe("--node-5");
  });

  it("moves up the ramp as the posterior rises", () => {
    const steps = [0.1, 0.3, 0.6, 0.85, 0.99].map((posterior) => toneOf(assessed(posterior)));

    expect(new Set(steps).size).toBe(5);
    expect(steps).toEqual(["--node-1", "--node-2", "--node-3", "--node-4", "--node-5"]);
  });

  it("changes step exactly at the mastery threshold, not near it", () => {
    /** The palest step has to mean "counts as learned" and nothing looser. */
    expect(toneOf(assessed(0.9499))).toBe("--node-4");
    expect(toneOf(assessed(0.95))).toBe("--node-5");
  });

  it("separates two failing learners that the old two-state fill drew alike", () => {
    /**
     * Both are below the threshold and would previously have shared one colour. A learner at
     * 0.20 and one at 0.90 are in very different places, and the graph now says so.
     */
    expect(toneOf(assessed(0.2))).not.toBe(toneOf(assessed(0.9)));
  });

  it("never gives an unassessed concept a step on the ramp", () => {
    /**
     * The distinction the whole design protects: no evidence is not a low score. Drawing them
     * alike would show the average learner's ignorance as this learner's failure.
     */
    const tone = toneOf(unassessed);

    expect(tone).toBe(HATCH);
    expect(tone).not.toMatch(/^--node-\d$/);
  });

  it("holds at the ends rather than running off the ramp", () => {
    expect(toneOf(assessed(0))).toBe("--node-1");
    expect(toneOf(assessed(1))).toBe("--node-5");
  });
});

describe("paint", () => {
  it("resolves a step to its custom property", () => {
    expect(paint("--node-3", "h1")).toBe("var(--node-3)");
  });

  it("resolves the unassessed tone to the hatch pattern it was given", () => {
    expect(paint(HATCH, "h1")).toBe("url(#h1)");
  });

  it("uses the id it is handed, so two graphs on one page do not share a pattern", () => {
    expect(paint(HATCH, "second")).toBe("url(#second)");
  });
});
