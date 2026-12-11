/** Motion skill: choose the cheapest wrist angle and arm posture, move there, finish with a straight line. */
import { planPath } from './planner.js';

const HOVER = 0.07; // m above the grasp / place point
const QUARTER_TURNS = [0, Math.PI / 2, -Math.PI / 2, Math.PI]; // the box is square, so all grip equally
const VMAX = [2.2, 2.0, 2.4, 3.2, 3.2, 4.0];
const estimate = (a, b) => Math.max(...a.map((v, i) => Math.abs(b[i] - v) / VMAX[i]));

export function createMotion(tools, recorder, { speed = 1.0 } = {}) {
  const pose = (point, yaw, lift = 0) => ({ position: [point[0], point[1], point[2] + lift], yaw });
  const here = () => tools.getJointPositions().data;

  /** Rotation matrix of the gripper for a joint configuration. */
  const rotationOf = (q) => tools.computeFK(q).data.tcp.orientation.rotationMatrix;

  /** Every (wrist angle, posture) that can hover above the point, cheapest first. */
  /** Rehearse the final straight line before committing to a posture. */
  function descentIsClear({ goal, yaw, target }) {
    let from = goal;
    for (let k = 1; k <= 5; k++) {
      const step = tools.solveIK(pose(target, yaw, HOVER * (1 - k / 5)), { seedJoints: from });
      if (!step.ok) return false;
      const check = tools.checkCollision({ fromJoints: from, toJoints: step.data.joints });
      if (!check.ok || check.data.colliding) return false;
      from = step.data.joints;
    }
    return true;
  }

  // `aim(rotation)` lets the target depend on how the wrist ends up turned.
  function options(point, yaw, aim) {
    const start = here();
    return QUARTER_TURNS.flatMap((turn) => {
      const probe = tools.solveIK(pose(point, yaw + turn, HOVER));
      if (!probe.ok) return [];
      const target = aim ? aim(rotationOf(probe.data.joints)) : point;
      const ik = tools.solveIK(pose(target, yaw + turn, HOVER));
      if (!ik.ok) return [];
      return ik.data.allSolutions
        .map((s) => ({ goal: s.joints || s, yaw: yaw + turn, target }))
        .filter((o) => descentIsClear(o));
    }).sort((x, y) => estimate(start, x.goal) - estimate(start, y.goal));
  }

  function reach(point, yaw, label, aim) {
    // Plan the three most promising options and keep the fastest real path.
    let best = null;
    let planned = 0;
    for (const option of options(point, yaw, aim)) {
      const plan = planPath(tools, here(), option.goal);
      if (!plan) continue;
      if (!best || plan.time < best.plan.time) best = { ...option, plan };
      if (++planned === 3) break;
    }
    if (!best) throw new Error(`${label}: no collision-free route found`);

    for (const q of best.plan.waypoints) {
      const res = tools.moveJoints(q, { speedScale: speed });
      if (!res.ok) throw new Error(`${label}: ${res.message}`);
    }
    const down = tools.moveToPose(pose(best.target, best.yaw), { mode: 'linear', speedScale: speed });
    if (!down.ok) throw new Error(`${label}: descent rejected (${down.code})`);
    recorder.log(label, `${best.plan.waypoints.length} segment(s), margin ${best.plan.margin * 1000} mm, then straight descent`);
    return { yaw: best.yaw, target: best.target };
  }

  function lift(point, yaw) {
    const res = tools.moveToPose(pose(point, yaw, HOVER), { mode: 'linear', speedScale: speed });
    if (!res.ok) recorder.log('lift', `straight lift not possible (${res.code}); planner will route from here`);
  }

  return { reach, lift };
}
