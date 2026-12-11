/**
 * Time-optimising joint-space planner (RRT-Connect + smoothing).
 * Several deterministic searches run; the path with the lowest predicted
 * execution time wins. Uses only the public checkCollision tool.
 */
const LIMITS = [[-2.967, 2.967], [-1.745, 2.094], [-2.269, 2.094], [-3.142, 3.142], [-2.094, 2.094], [-3.142, 3.142]];
const VMAX = [2.2, 2.0, 2.4, 3.2, 3.2, 4.0]; // rad/s, docs/API_AND_ROBOT.md
const OVERHEAD = 0.15; // s per move command
const STEP = 0.25; // rad
export const SAFETY_MARGIN = 0.008; // m

const dist = (a, b) => Math.hypot(...a.map((v, i) => v - b[i]));
const lerp = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
const moveTime = (a, b) => Math.max(...a.map((v, i) => Math.abs(b[i] - v) / VMAX[i]));

/** Predicted seconds to execute a path (what we actually minimise). */
export const pathTime = (path) => path.slice(1).reduce((t, q, i) => t + moveTime(path[i], q) + OVERHEAD, 0);

function seeded(seed) {
  let s = seed;
  return () => (s = (s * 48271) % 2147483647) / 2147483647;
}

export function makeEdgeCheck(tools, margin) {
  return (from, to) => {
    const res = tools.checkCollision({ fromJoints: from, toJoints: to }, { safetyMargin: margin });
    return res.ok && !res.data.colliding;
  };
}

function search(edge, start, goal, random, maxIterations) {
  let a = [{ q: start, parent: null }];
  let b = [{ q: goal, parent: null }];
  const nearest = (tree, q) => tree.reduce((best, n) => (dist(n.q, q) < dist(best.q, q) ? n : best));
  const extend = (tree, target) => {
    const from = nearest(tree, target);
    const d = dist(from.q, target);
    const q = d <= STEP ? target : lerp(from.q, target, STEP / d);
    if (!edge(from.q, q)) return null;
    const node = { q, parent: from };
    tree.push(node);
    return node;
  };
  const trace = (node) => (node ? [...trace(node.parent), node.q] : []);

  for (let i = 0; i < maxIterations; i++) {
    const grown = extend(a, LIMITS.map(([lo, hi]) => lo + random() * (hi - lo)));
    if (grown) {
      let other = extend(b, grown.q);
      while (other && other.q !== grown.q) other = extend(b, grown.q);
      if (other) {
        const path = [...trace(grown), ...trace(other).reverse().slice(1)];
        return path[0] === start ? path : path.reverse();
      }
    }
    [a, b] = [b, a];
  }
  return null;
}

/** Jump straight to the furthest waypoint that is still reachable. */
function shortcut(path, edge) {
  const out = [path[0]];
  let i = 0;
  while (i < path.length - 1) {
    let j = path.length - 1;
    while (j > i + 1 && !edge(path[i], path[j])) j--;
    out.push(path[j]);
    i = j;
  }
  return out;
}

/** Cut corners: join random points part-way along two segments if that is faster. */
function smooth(path, edge, random, rounds) {
  for (let r = 0; r < rounds && path.length > 2; r++) {
    const i = Math.floor(random() * (path.length - 2));
    const j = i + 1 + Math.floor(random() * (path.length - 2 - i));
    const p = lerp(path[i], path[i + 1], random());
    const q = lerp(path[j], path[j + 1], random());
    const candidate = [...path.slice(0, i + 1), p, q, ...path.slice(j + 1)];
    if (pathTime(candidate) < pathTime(path) && edge(p, q) && edge(path[i], p) && edge(q, path[j + 1])) {
      path = candidate;
    }
  }
  return shortcut(path, edge);
}

/**
 * @returns {{ waypoints: number[][], time: number, margin: number } | null}
 * waypoints excludes the start configuration.
 */
export function planPath(tools, start, goal, { attempts = 6, maxIterations = 2500, rounds = 150 } = {}) {
  for (const margin of [SAFETY_MARGIN, 0]) {
    const edge = makeEdgeCheck(tools, margin);
    let best = null;
    if (edge(start, goal)) best = [start, goal];
    else {
      for (let n = 0; n < attempts; n++) {
        const random = seeded(12345 + n * 7919);
        const raw = search(edge, start, goal, random, maxIterations);
        if (!raw) continue;
        const path = smooth(shortcut(raw, edge), edge, random, rounds);
        if (!best || pathTime(path) < pathTime(best)) best = path;
      }
    }
    if (best) return { waypoints: best.slice(1), time: pathTime(best), margin };
  }
  return null;
}
