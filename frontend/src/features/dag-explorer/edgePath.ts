/**
 * The curve one edge takes between two nodes.
 *
 * Straight lines were drawn here before. On a layered graph they leave every node at a
 * different angle, so a node with six prerequisites grows a fan of diagonals and the whole
 * picture reads as a tangle rather than a set of connections.
 *
 * A cubic bezier that leaves the source horizontally and arrives at the target horizontally
 * fixes that. Every line meets a node square-on, so the eye follows a connection out of one
 * box and into the next instead of tracking a slope. It is the convention flow editors settled
 * on for the same reason.
 */

export interface EdgeEnds {
  readonly x1: number;
  readonly y1: number;
  readonly x2: number;
  readonly y2: number;
}

// How far the curve runs horizontally before it starts bending. Long enough that a link
// crossing several layers still leaves and lands flat rather than becoming a diagonal with
// rounded ends, and never more than half the span - past that the two control points cross,
// the curve doubles back, and a short edge picks up a visible S-kink.
//
// The clamp is not theoretical. Adjacent layers sit 220 apart and a node is 168 wide, so the
// gap between two boxes is 52 and the minimum below already consumes exactly half of it. The
// current values happen to land on the boundary; a later change to either constant would push
// them over it, and this makes the guarantee structural rather than lucky.
const MINIMUM_REACH = 26;
const REACH_FRACTION = 0.45;

/**
 * A path that leaves `(x1, y1)` heading right and arrives at `(x2, y2)` heading right.
 *
 * The backward case is handled rather than assumed away. The layering puts every prerequisite
 * in an earlier layer than its dependent, so `x2` should always exceed `x1`; if that ever stops
 * being true the curve bows outward far enough to stay readable instead of collapsing into a
 * flat line through both nodes.
 */
export function edgePath({ x1, y1, x2, y2 }: EdgeEnds): string {
  const span = x2 - x1;
  const drop = Math.abs(y2 - y1);

  const reach =
    span > 0
      ? Math.min(Math.max(span * REACH_FRACTION, MINIMUM_REACH), span / 2)
      : Math.max(Math.abs(span) * REACH_FRACTION, drop * 0.35, MINIMUM_REACH * 2);

  const c1 = at(x1 + reach);
  const c2 = at(x2 - reach);
  const start = `${at(x1)},${at(y1)}`;
  const end = `${at(x2)},${at(y2)}`;

  return `M${start} C${c1},${at(y1)} ${c2},${at(y2)} ${end}`;
}

/** Two decimals is below a pixel at any zoom this is drawn at, and keeps the markup readable. */
function at(value: number): string {
  return (Math.round(value * 100) / 100).toString();
}
