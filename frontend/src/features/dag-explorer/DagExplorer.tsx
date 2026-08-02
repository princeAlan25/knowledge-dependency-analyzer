/**
 * The prerequisite graph behind one diagnosis, drawn.
 *
 * Only the ancestor closure of the failed component is shown. That is exactly the region the
 * tracer could have walked, so drawing more would imply it weighed components it never
 * reached. On this dataset that is tens of nodes rather than the full 835.
 */

import { useMemo } from "react";

import { stateOf, type ComponentState } from "@entities/mastery-state/model";
import type { PrerequisiteEdge } from "@shared/api/contracts";
import { cx } from "@shared/lib/cx";
import { ancestorClosure, layoutDag } from "@shared/lib/dagLayout";

import styles from "./DagExplorer.module.css";

const NODE_WIDTH = 168;
const NODE_HEIGHT = 40;

export interface DagExplorerProps {
  readonly failedComponentId: string;
  readonly edges: readonly PrerequisiteEdge[];
  readonly states: ReadonlyMap<string, ComponentState>;
  readonly onPath: ReadonlySet<string>;
  readonly gapComponentId: string | null;
}

function classFor(state: ComponentState, isGap: boolean, isOnPath: boolean): string {
  const verdict =
    state.kind === "unassessed"
      ? styles.unassessed
      : state.mastered
        ? styles.mastered
        : styles.notMastered;
  return cx(styles.node, verdict, isOnPath && styles.onPath, isGap && styles.gap);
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
  const layout = useMemo(() => {
    const closure = ancestorClosure(failedComponentId, edges);
    return layoutDag(closure.nodes, closure.edges);
  }, [failedComponentId, edges]);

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
        <g>
          {layout.edges.map((edge) => {
            const traced = onPath.has(edge.prerequisiteId) && onPath.has(edge.dependentId);
            return (
              <line
                key={`${edge.prerequisiteId}->${edge.dependentId}`}
                x1={edge.x1 + NODE_WIDTH / 2}
                y1={edge.y1}
                x2={edge.x2 - NODE_WIDTH / 2}
                y2={edge.y2}
                className={traced ? styles.edgeTraced : styles.edge}
              />
            );
          })}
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
                  rx={4}
                  className={classFor(state, isGap, onPath.has(node.id))}
                />
                <text className={styles.label} textAnchor="middle" dy="0.32em">
                  {node.id.length > 22 ? `${node.id.slice(0, 21)}…` : node.id}
                </text>
                {state.kind === "assessed" && state.weak ? (
                  <text className={styles.weakMark} x={NODE_WIDTH / 2 - 12} dy="0.32em">
                    ?
                  </text>
                ) : null}
              </g>
            );
          })}
        </g>
      </svg>
    </div>
  );
}
