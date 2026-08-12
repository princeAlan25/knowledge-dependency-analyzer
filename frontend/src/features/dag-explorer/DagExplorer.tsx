/**
 * The prerequisite graph behind one diagnosis, drawn.
 *
 * Only the ancestor closure of the failed component is shown. That is exactly the region the
 * tracer could have walked, so drawing more would imply it weighed components it never
 * reached. On this dataset that is tens of nodes rather than the full 835.
 */

import { useId, useMemo } from "react";

import { stateOf, type ComponentState } from "@entities/mastery-state/model";
import type { PrerequisiteEdge } from "@shared/api/contracts";
import { cx } from "@shared/lib/cx";
import { ancestorClosure, layoutDag } from "@shared/lib/dagLayout";

import styles from "./DagExplorer.module.css";
import { edgePath } from "./edgePath";
import { paint, toneOf } from "./tone";

const NODE_WIDTH = 168;
const NODE_HEIGHT = 40;

export interface DagExplorerProps {
  readonly failedComponentId: string;
  readonly edges: readonly PrerequisiteEdge[];
  readonly states: ReadonlyMap<string, ComponentState>;
  readonly onPath: ReadonlySet<string>;
  readonly gapComponentId: string | null;
}

function describe(componentId: string, state: ComponentState, isGap: boolean): string {
  if (state.kind === "unassessed") return `${componentId}: not assessed`;
  const verdict = state.mastered ? "mastered" : "not mastered";
  const weak = state.weak ? ", evidence too weak to be relied on" : "";
  const gap = isGap ? ", named as the gap" : "";
  return `${componentId}: ${verdict}, posterior ${state.posterior.toFixed(3)}${weak}${gap}`;
}

export function DagExplorer({
  failedComponentId,
  edges,
  states,
  onPath,
  gapComponentId,
}: DagExplorerProps) {
  const hatchId = useId();

  const layout = useMemo(() => {
    const closure = ancestorClosure(failedComponentId, edges);
    return layoutDag(closure.nodes, closure.edges);
  }, [failedComponentId, edges]);

  const isTraced = (edge: { prerequisiteId: string; dependentId: string }): boolean =>
    onPath.has(edge.prerequisiteId) && onPath.has(edge.dependentId);

  const hasPrerequisites = useMemo(
    () => new Set(layout.edges.map((edge) => edge.dependentId)),
    [layout.edges],
  );
  const hasDependents = useMemo(
    () => new Set(layout.edges.map((edge) => edge.prerequisiteId)),
    [layout.edges],
  );

  if (layout.nodes.length === 0) {
    return <p className={styles.empty}>Nothing to draw for {failedComponentId}.</p>;
  }

  return (
    <div className={styles.canvas}>
      <svg
        width={layout.width + NODE_WIDTH}
        height={layout.height + NODE_HEIGHT}
        role="img"
        aria-label={`Prerequisite graph behind ${failedComponentId}, ${String(layout.nodes.length)} components`}
      >
        <defs>
          {/* What "never asked" looks like. A hatch rather than a colour, so the one
              distinction that must never blur - no evidence versus a poor result - survives
              greyscale and colour-vision deficiency now that the dashed border is gone. */}
          <pattern
            id={hatchId}
            width={6}
            height={6}
            patternTransform="rotate(45)"
            patternUnits="userSpaceOnUse"
          >
            <rect width={6} height={6} className={styles.hatchGround} />
            <line x1={0} y1={0} x2={0} y2={6} className={styles.hatchLine} />
          </pattern>
        </defs>

        {/* Traced edges are drawn after the rest, so the walked path lies over the others
            instead of disappearing under whichever edge happened to come later in the list. */}
        <g>
          {[...layout.edges]
            .sort((a, b) => Number(isTraced(a)) - Number(isTraced(b)))
            .map((edge) => (
              <path
                key={`${edge.prerequisiteId}->${edge.dependentId}`}
                d={edgePath({
                  x1: edge.x1 + NODE_WIDTH / 2,
                  y1: edge.y1,
                  x2: edge.x2 - NODE_WIDTH / 2,
                  y2: edge.y2,
                })}
                /* The colour of the concept it leads to. A connection then reads as belonging
                   to its destination, which is the thing the reader is travelling towards. */
                stroke={paint(toneOf(stateOf(states, edge.dependentId)), hatchId)}
                className={isTraced(edge) ? styles.edgeTraced : styles.edge}
              />
            ))}
        </g>
        <g>
          {layout.nodes.map((node) => {
            const state = stateOf(states, node.id);
            const isGap = node.id === gapComponentId;
            return (
              <g key={node.id} transform={`translate(${String(node.x)}, ${String(node.y)})`}>
                <title>{describe(node.id, state, isGap)}</title>
                <rect
                  x={-NODE_WIDTH / 2}
                  y={-NODE_HEIGHT / 2}
                  width={NODE_WIDTH}
                  height={NODE_HEIGHT}
                  rx={6}
                  fill={paint(toneOf(state), hatchId)}
                  className={cx(styles.node, isGap && styles.gap)}
                />
                {/* The gap is the answer, and with borders gone it needs something other than
                    hue to find it by. A solid bar on the leading edge, inside the box. */}
                {isGap ? (
                  <rect
                    x={-NODE_WIDTH / 2}
                    y={-NODE_HEIGHT / 2}
                    width={4}
                    height={NODE_HEIGHT}
                    className={styles.gapMark}
                  />
                ) : null}
                <text
                  className={cx(styles.label, isGap && styles.labelGap)}
                  textAnchor="middle"
                  dy="0.32em"
                >
                  {node.id.length > 22 ? `${node.id.slice(0, 21)}…` : node.id}
                </text>
                {state.kind === "assessed" && state.weak ? (
                  <text className={styles.weakMark} x={NODE_WIDTH / 2 - 12} dy="0.32em">
                    ?
                  </text>
                ) : null}

                {/* Ports, drawn only where a connection actually lands. A stub on a node with
                    nothing attached would promise an edge that does not exist. */}
                {hasPrerequisites.has(node.id) ? (
                  <circle cx={-NODE_WIDTH / 2} cy={0} r={3} className={styles.port} />
                ) : null}
                {hasDependents.has(node.id) ? (
                  <circle cx={NODE_WIDTH / 2} cy={0} r={3} className={styles.port} />
                ) : null}
              </g>
            );
          })}
        </g>
      </svg>
    </div>
  );
}
