import { describe, expect, it } from "vitest";

import { ancestorClosure, layoutDag, type LayoutEdge } from "./dagLayout";

const edge = (prerequisiteId: string, dependentId: string): LayoutEdge => ({
  prerequisiteId,
  dependentId,
});

// base -> mid -> top, with side also feeding top, and an unrelated pair off to one side.
const EDGES = [edge("base", "mid"), edge("mid", "top"), edge("side", "top"), edge("x", "y")];

describe("ancestorClosure", () => {
  it("keeps everything the target presupposes and the target itself", () => {
    const { nodes } = ancestorClosure("top", EDGES);
    expect(nodes).toEqual(["base", "mid", "side", "top"]);
  });

  it("excludes components the target does not depend on", () => {
    const { nodes } = ancestorClosure("top", EDGES);
    expect(nodes).not.toContain("x");
    expect(nodes).not.toContain("y");
  });

  it("keeps only edges with both ends inside the closure", () => {
    const { edges } = ancestorClosure("top", EDGES);
    expect(edges).toHaveLength(3);
    expect(edges.every((e) => e.prerequisiteId !== "x")).toBe(true);
  });

  it("returns just the target when it has no prerequisites", () => {
    expect(ancestorClosure("base", EDGES).nodes).toEqual(["base"]);
  });

  it("terminates on a diamond, visiting the shared ancestor once", () => {
    const diamond = [edge("a", "b"), edge("a", "c"), edge("b", "d"), edge("c", "d")];
    expect(ancestorClosure("d", diamond).nodes).toEqual(["a", "b", "c", "d"]);
  });
});

describe("layoutDag", () => {
  const layerOf = (nodes: readonly { id: string; layer: number }[], id: string) =>
    nodes.find((node) => node.id === id)?.layer;

  it("places a prerequisite in a lower layer than what depends on it", () => {
    const { nodes } = layoutDag(["base", "mid", "top"], EDGES);

    expect(layerOf(nodes, "base")).toBe(0);
    expect(layerOf(nodes, "mid")).toBe(1);
    expect(layerOf(nodes, "top")).toBe(2);
  });

  it("uses the longest path, so a shortcut does not pull a node forward", () => {
    // `a` reaches `d` directly and also through `b` and `c`; `d` belongs after the long way.
    const withShortcut = [edge("a", "b"), edge("b", "c"), edge("c", "d"), edge("a", "d")];
    const { nodes } = layoutDag(["a", "b", "c", "d"], withShortcut);

    expect(layerOf(nodes, "d")).toBe(3);
  });

  it("never points an edge backwards", () => {
    const { nodes, edges } = layoutDag(["base", "mid", "side", "top"], EDGES);
    const layers = new Map(nodes.map((node) => [node.id, node.layer]));

    for (const e of edges) {
      expect(layers.get(e.prerequisiteId)!).toBeLessThan(layers.get(e.dependentId)!);
    }
  });

  it("gives every node a position", () => {
    const { nodes } = layoutDag(["base", "mid", "side", "top"], EDGES);

    expect(nodes).toHaveLength(4);
    expect(nodes.every((node) => Number.isFinite(node.x) && Number.isFinite(node.y))).toBe(true);
  });

  it("does not stack two nodes of the same layer on each other", () => {
    const { nodes } = layoutDag(["base", "side", "other"], [edge("base", "other")]);
    const sources = nodes.filter((node) => node.layer === 0);

    expect(new Set(sources.map((node) => node.y)).size).toBe(sources.length);
  });

  it("is deterministic, so the same diagnosis always draws the same way", () => {
    const first = layoutDag(["base", "mid", "side", "top"], EDGES);
    const second = layoutDag(["top", "side", "mid", "base"], [...EDGES].reverse());

    expect(second.nodes).toEqual(first.nodes);
  });

  it("ignores edges pointing outside the given node set", () => {
    const { edges } = layoutDag(["base", "mid"], EDGES);

    expect(edges).toHaveLength(1);
    expect(edges[0]!.dependentId).toBe("mid");
  });

  it("handles a single node with no edges", () => {
    const { nodes, edges, width, height } = layoutDag(["alone"], []);

    expect(nodes).toHaveLength(1);
    expect(edges).toHaveLength(0);
    expect(width).toBeGreaterThan(0);
    expect(height).toBeGreaterThan(0);
  });

  it("handles an empty graph without producing a negative canvas", () => {
    const { width, height } = layoutDag([], []);

    expect(width).toBeGreaterThanOrEqual(0);
    expect(height).toBeGreaterThanOrEqual(0);
  });

  it("sizes the canvas to hold every node it placed", () => {
    const { nodes, width, height } = layoutDag(["base", "mid", "side", "top"], EDGES);

    for (const node of nodes) {
      expect(node.x).toBeLessThanOrEqual(width);
      expect(node.y).toBeLessThanOrEqual(height);
    }
  });
});
