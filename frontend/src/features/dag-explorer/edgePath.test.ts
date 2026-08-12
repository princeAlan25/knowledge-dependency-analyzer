import { describe, expect, it } from "vitest";

import { edgePath } from "./edgePath";

interface Curve {
  readonly x1: number;
  readonly y1: number;
  readonly c1x: number;
  readonly c1y: number;
  readonly c2x: number;
  readonly c2y: number;
  readonly x2: number;
  readonly y2: number;
}

/** `M x,y C c1x,c1y c2x,c2y x2,y2` read back as named points. */
function curve(path: string): Curve {
  const values = path
    .replace(/[MC]/g, " ")
    .split(/[\s,]+/)
    .filter((part) => part !== "")
    .map(Number);

  if (values.length !== 8 || values.some(Number.isNaN)) {
    throw new Error(`not a single cubic bezier: ${path}`);
  }

  return {
    x1: values[0]!,
    y1: values[1]!,
    c1x: values[2]!,
    c1y: values[3]!,
    c2x: values[4]!,
    c2y: values[5]!,
    x2: values[6]!,
    y2: values[7]!,
  };
}

describe("edgePath", () => {
  it("starts and ends exactly where it was asked to", () => {
    const { x1, y1, x2, y2 } = curve(edgePath({ x1: 10, y1: 20, x2: 200, y2: 90 }));

    expect([x1, y1]).toEqual([10, 20]);
    expect([x2, y2]).toEqual([200, 90]);
  });

  it("leaves the source horizontally", () => {
    /** The first control point shares the start's y, so the curve departs flat. */
    const { y1, c1y } = curve(edgePath({ x1: 0, y1: 40, x2: 300, y2: 160 }));

    expect(c1y).toBe(y1);
  });

  it("arrives at the target horizontally", () => {
    const { c2y, y2 } = curve(edgePath({ x1: 0, y1: 40, x2: 300, y2: 160 }));

    expect(c2y).toBe(y2);
  });

  it("reaches out from the source and back from the target", () => {
    const { x1, c1x, c2x, x2 } = curve(edgePath({ x1: 0, y1: 0, x2: 400, y2: 0 }));

    expect(c1x).toBeGreaterThan(x1);
    expect(c2x).toBeLessThan(x2);
  });

  it("does not kink at any span, however short", () => {
    /**
     * Control points that cross make the curve double back, and a short edge picks up a
     * visible S-kink. 52 is the real minimum today - layers sit 220 apart and a node is 168
     * wide - and the minimum reach consumes exactly half of it, so this is checked well below
     * the current value in case either constant changes.
     */
    for (const span of [4, 12, 26, 40, 52, 53, 120, 272]) {
      const { c1x, c2x } = curve(edgePath({ x1: 0, y1: 0, x2: span, y2: 40 }));

      expect(c1x, `span ${String(span)} crossed its control points`).toBeLessThanOrEqual(c2x);
    }
  });

  it("still curves when the two nodes sit at the same height", () => {
    /** A straight horizontal run is fine, but it must stay a curve command, not a line. */
    expect(edgePath({ x1: 0, y1: 50, x2: 200, y2: 50 })).toContain("C");
  });

  it("bows outward rather than collapsing when the target is to the left", () => {
    /**
     * The layering should never produce this - every prerequisite sits in an earlier layer.
     * If it ever does, the curve has to stay visible instead of flattening into a line that
     * runs back through both boxes.
     */
    const { x1, c1x, c2x, x2 } = curve(edgePath({ x1: 300, y1: 0, x2: 100, y2: 80 }));

    expect(c1x).toBeGreaterThan(x1);
    expect(c2x).toBeLessThan(x2);
  });

  it("rounds coordinates rather than emitting full float precision", () => {
    const path = edgePath({ x1: 1 / 3, y1: 2 / 3, x2: 100 / 3, y2: 200 / 3 });

    expect(path).not.toMatch(/\d\.\d{3}/);
  });
});
