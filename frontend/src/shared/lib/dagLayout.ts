/**
 * A layered layout for a prerequisite DAG.
 *
 * Written rather than taken from a layout library. The graphs drawn here are small — the
 * ancestor closure of one component, tens of nodes — the algorithm is two well-understood
 * passes, and having it in the repository means the layout can be explained and tested
 * rather than being a dependency whose output has to be trusted.
 *
 * Pass one assigns each node to a layer by longest path from a source, so an edge always
 * points from a lower layer to a higher one and prerequisites are drawn before what depends
 * on them. Pass two orders each layer by the mean position of its prerequisites, the standard
 * barycentre heuristic, which reduces edge crossings without pretending to minimise them.
 *
 * Ties break on the component id throughout, so the same graph always draws the same way. A
 * layout that shifted between renders would make two screenshots of the same diagnosis look
 * like two different diagnoses.
 */

export interface LayoutEdge {
  readonly prerequisiteId: string;
  readonly dependentId: string;
}

export interface PositionedNode {
  readonly id: string;
  readonly layer: number;
  readonly order: number;
  readonly x: number;
  readonly y: number;
}

export interface PositionedEdge {
  readonly prerequisiteId: string;
  readonly dependentId: string;
  readonly x1: number;
  readonly y1: number;
  readonly x2: number;
  readonly y2: number;
}

export interface DagLayout {
  readonly nodes: readonly PositionedNode[];
  readonly edges: readonly PositionedEdge[];
  readonly width: number;
  readonly height: number;
}

export interface LayoutOptions {
  readonly columnWidth?: number;
  readonly rowHeight?: number;
  readonly marginX?: number;
  readonly marginY?: number;
}

const DEFAULTS = {
  columnWidth: 220,
  rowHeight: 76,
  marginX: 120,
  marginY: 48,
} as const;

/**
 * Every component `target` transitively presupposes, plus `target` itself.
 *
 * This is exactly the region a backward trace could walk, which is why it is the region the
 * dashboard draws: showing more would imply the tracer considered components it never could.
 */
export function ancestorClosure(
  target: string,
  edges: readonly LayoutEdge[],
): { nodes: string[]; edges: LayoutEdge[] } {
  const prerequisitesOf = new Map<string, string[]>();
  for (const edge of edges) {
    const existing = prerequisitesOf.get(edge.dependentId);
    if (existing) existing.push(edge.prerequisiteId);
    else prerequisitesOf.set(edge.dependentId, [edge.prerequisiteId]);
  }

  const included = new Set<string>([target]);
  const queue = [target];
  while (queue.length > 0) {
    const current = queue.pop();
    if (current === undefined) break;
    for (const prerequisite of prerequisitesOf.get(current) ?? []) {
      if (!included.has(prerequisite)) {
        included.add(prerequisite);
        queue.push(prerequisite);
      }
    }
  }

  return {
    nodes: [...included].sort(),
    edges: edges
      .filter((edge) => included.has(edge.prerequisiteId) && included.has(edge.dependentId))
      .sort(
        (a, b) =>
          a.prerequisiteId.localeCompare(b.prerequisiteId) ||
          a.dependentId.localeCompare(b.dependentId),
      ),
  };
}

export function layoutDag(
  nodeIds: readonly string[],
  edges: readonly LayoutEdge[],
  options: LayoutOptions = {},
): DagLayout {
  const { columnWidth, rowHeight, marginX, marginY } = { ...DEFAULTS, ...options };
  const present = new Set(nodeIds);
  const relevant = edges.filter(
    (edge) => present.has(edge.prerequisiteId) && present.has(edge.dependentId),
  );

  const layers = assignLayers(nodeIds, relevant);
  const ordered = orderWithinLayers(nodeIds, relevant, layers);

  const nodes: PositionedNode[] = ordered.map((node) => ({
    ...node,
    x: marginX + node.layer * columnWidth,
    y: marginY + node.order * rowHeight,
  }));

  const byId = new Map(nodes.map((node) => [node.id, node]));
  const positionedEdges: PositionedEdge[] = [];
  for (const edge of relevant) {
    const from = byId.get(edge.prerequisiteId);
    const to = byId.get(edge.dependentId);
    if (!from || !to) continue;
    positionedEdges.push({
      prerequisiteId: edge.prerequisiteId,
      dependentId: edge.dependentId,
      x1: from.x,
      y1: from.y,
      x2: to.x,
      y2: to.y,
    });
  }

  const maxLayer = nodes.reduce((most, node) => Math.max(most, node.layer), 0);
  const maxOrder = nodes.reduce((most, node) => Math.max(most, node.order), 0);

  return {
    nodes,
    edges: positionedEdges,
    width: marginX * 2 + maxLayer * columnWidth,
    height: marginY * 2 + maxOrder * rowHeight,
  };
}

/**
 * Longest path from a source. A node sits one layer beyond its deepest prerequisite, so no
 * edge ever points backwards and the drawing reads left to right as the walk does.
 */
function assignLayers(
  nodeIds: readonly string[],
  edges: readonly LayoutEdge[],
): Map<string, number> {
  const prerequisitesOf = new Map<string, string[]>();
  for (const id of nodeIds) prerequisitesOf.set(id, []);
  for (const edge of edges) prerequisitesOf.get(edge.dependentId)?.push(edge.prerequisiteId);

  const layers = new Map<string, number>();

  // Iterative rather than recursive: the depth bound on the backend is 200, and a browser
  // stack is not somewhere to discover that a graph is deeper than expected.
  const resolve = (start: string): number => {
    const stack: string[] = [start];
    while (stack.length > 0) {
      const current = stack[stack.length - 1];
      if (current === undefined) break;
      if (layers.has(current)) {
        stack.pop();
        continue;
      }
      const prerequisites = prerequisitesOf.get(current) ?? [];
      const pending = prerequisites.filter((id) => !layers.has(id));
      if (pending.length > 0) {
        stack.push(...pending);
        continue;
      }
      const deepest = prerequisites.reduce(
        (most, id) => Math.max(most, layers.get(id) ?? 0),
        -1,
      );
      layers.set(current, deepest + 1);
      stack.pop();
    }
    return layers.get(start) ?? 0;
  };

  for (const id of [...nodeIds].sort()) resolve(id);
  return layers;
}

function orderWithinLayers(
  nodeIds: readonly string[],
  edges: readonly LayoutEdge[],
  layers: Map<string, number>,
): { id: string; layer: number; order: number }[] {
  const prerequisitesOf = new Map<string, string[]>();
  for (const edge of edges) {
    const existing = prerequisitesOf.get(edge.dependentId);
    if (existing) existing.push(edge.prerequisiteId);
    else prerequisitesOf.set(edge.dependentId, [edge.prerequisiteId]);
  }

  const byLayer = new Map<number, string[]>();
  for (const id of [...nodeIds].sort()) {
    const layer = layers.get(id) ?? 0;
    const existing = byLayer.get(layer);
    if (existing) existing.push(id);
    else byLayer.set(layer, [id]);
  }

  const placed = new Map<string, number>();
  const result: { id: string; layer: number; order: number }[] = [];

  for (const layer of [...byLayer.keys()].sort((a, b) => a - b)) {
    const members = byLayer.get(layer) ?? [];
    const withBarycentre = members.map((id) => {
      const prerequisites = prerequisitesOf.get(id) ?? [];
      const positions = prerequisites
        .map((prerequisite) => placed.get(prerequisite))
        .filter((position): position is number => position !== undefined);
      const barycentre =
        positions.length === 0
          ? Number.POSITIVE_INFINITY
          : positions.reduce((total, position) => total + position, 0) / positions.length;
      return { id, barycentre };
    });

    // Nodes with no placed prerequisite sort last and among themselves by id, so a source in
    // this layer never displaces one whose position was actually derived.
    withBarycentre.sort((a, b) => a.barycentre - b.barycentre || a.id.localeCompare(b.id));

    withBarycentre.forEach(({ id }, order) => {
      placed.set(id, order);
      result.push({ id, layer, order });
    });
  }

  return result;
}
