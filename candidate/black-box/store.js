/**
 * Black Box: a handover that re-tests itself.
 * Each claim in handover.json names a probe that checks it against the simulator.
 *
 *   node candidate/black-box/store.js            print the handover
 *   node candidate/black-box/store.js verify     re-check every claim
 *   node candidate/black-box/store.js query slip search claims
 */
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import { ROBOT_MODEL } from '../../packages/robot-model/index.js';
import { SimulationEngine } from '../../packages/simulation-engine/index.js';
import { createRobotTools } from '../../packages/robot-tools/index.js';
import { solveIK as rawSolveIK } from '../../packages/kinematics/index.js';

export const BLACK_BOX_STATUS = { implemented: true, message: 'Self-verifying handover' };

const FILE = new URL('./handover.json', import.meta.url);
const MARKDOWN = new URL('./handover.md', import.meta.url);
const read = (rel) => fs.readFileSync(new URL(`../../${rel}`, import.meta.url), 'utf8');
const load = () => JSON.parse(fs.readFileSync(FILE, 'utf8'));
const scenario = (id) => JSON.parse(read(`scenarios/public/${id}.json`));
const toolsFor = (id) => createRobotTools(new SimulationEngine(scenario(id), { seed: 77 }));
const graspAt = (tools) => {
  const p = tools.getObjectPose('EM-01').data;
  tools.moveToPose({ position: [p.position[0], p.position[1], p.position[2] + 0.1], yaw: p.yaw });
  tools.moveToPose({ position: p.position, yaw: p.yaw }, { mode: 'linear' });
  return tools.closeGripper();
};

/** Each probe returns true when the verdict recorded for its claim still holds. */
const PROBES = {
  speedLimit() {
    const tools = toolsFor('baseline');
    const q = tools.getJointPositions().data;
    return tools.moveJoints(q, { speedScale: 1.0 }).ok && tools.moveJoints(q, { speedScale: 1.01 }).code === 'SPEED_LIMIT_EXCEEDED';
  },
  barrierHeight: () => scenario('obstacle_barrier').obstacles.some((o) => o.size?.[2] === 0.42),
  slipNotIK() {
    const tools = toolsFor('soak_test_fault');
    const first = graspAt(tools);
    tools.openGripper();
    return first.code === 'GRIPPER_SLIP_FAULT' && tools.closeGripper().ok;
  },
  retryImplemented() {
    const code = read('candidate/strategies/grasp.js');
    return code.includes('maxAttempts') && code.includes('openGripper');
  },
  ikSeed() {
    const pose = { position: [0.46, 0.34, 0.2], yaw: 0 };
    const tools = toolsFor('baseline');
    tools.moveToPose({ position: [0.46, -0.34, 0.2], yaw: 3.0 });
    const current = tools.getJointPositions().data;
    const same = (a, b) => a.every((v, i) => Math.abs(v - b[i]) < 1e-9);
    return same(tools.solveIK(pose).data.joints, rawSolveIK(pose, { seedJoints: current }).joints)
      && same(rawSolveIK(pose).joints, rawSolveIK(pose, { seedJoints: ROBOT_MODEL.homeJoints }).joints);
  },
  toolOffset: () => ROBOT_MODEL.dimensions.dTool === 0.14,
  graspAndDrop() {
    const tools = toolsFor('baseline');
    if (!graspAt(tools).ok) return false;
    tools.moveToPose({ position: [0.46, -0.34, 0.2], yaw: 0 }, { mode: 'linear' });
    return ROBOT_MODEL.gripper.graspRadiusXY === 0.032 && tools.openGripper().code === 'UNSAFE_DROP_HEIGHT';
  },
  heldPoseExact() {
    const tools = toolsFor('soak_test_fault');
    const truth = scenario('soak_test_fault').objects[0].position;
    const noisy = tools.getObjectPose('EM-01').data.position;
    graspAt(tools);
    tools.openGripper();
    tools.closeGripper();
    const held = tools.getObjectPose('EM-01').data.position;
    return Math.hypot(noisy[0] - truth[0], noisy[1] - truth[1]) > 0.001 && Math.hypot(held[0] - truth[0], held[1] - truth[1]) < 1e-6;
  },
};

export function verifyClaims() {
  return load().claims.map((c) => {
    let holds = false;
    try { holds = Boolean(PROBES[c.probe]?.()); } catch { holds = false; }
    return { ...c, holds };
  });
}

export async function saveEntry(entry) {
  if (!entry?.id || !entry.claim || !entry.status || !entry.source) {
    return { ok: false, message: 'An entry needs id, status, claim and source.' };
  }
  const data = load();
  data.claims = [...data.claims.filter((c) => c.id !== entry.id), entry];
  fs.writeFileSync(FILE, `${JSON.stringify(data, null, 2)}\n`);
  return { ok: true, entry };
}

export async function listEntries() {
  return { ok: true, entries: load().claims };
}

export async function queryEntries({ text = '', status } = {}) {
  const needle = text.toLowerCase();
  const entries = load().claims.filter((c) => (!status || c.status === status) && JSON.stringify(c).toLowerCase().includes(needle));
  return { ok: true, entries };
}

export async function exportHandover() {
  const d = load();
  const row = (c) => `- **${c.id}** ${c.claim}${c.truth ? `\n  - Truth: ${c.truth}` : ''}\n  - Source: ${c.source.join(', ')}`;
  const section = (title, status) => `## ${title}\n${d.claims.filter((c) => c.status === status).map(row).join('\n')}\n`;
  const summary = [
    `# ${d.title}`,
    `Updated ${d.updated}. Re-check with \`node candidate/black-box/store.js verify\`.\n`,
    `## Start here\n${d.context.map((x) => `- ${x}`).join('\n')}\n`,
    section('Verified facts', 'VERIFIED'),
    section('FALSE claims - do not repeat', 'FALSE'),
    section('Outdated claims', 'OUTDATED'),
    section('Partly true', 'PARTLY TRUE'),
    `## What changed in the workcell\n${d.workcell.map((x) => `- ${x}`).join('\n')}\n`,
    `## Code that matters\n${Object.entries(d.codeMap).map(([f, w]) => `- \`${f}\`: ${w}`).join('\n')}\n`,
    `## Next actions\n${d.nextActions.map((x) => `- ${x}`).join('\n')}\n`,
  ].join('\n');
  return { ok: true, summary };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [command, term] = process.argv.slice(2);
  if (command === 'verify') {
    const results = verifyClaims();
    for (const r of results) console.log(`${r.holds ? 'PASS' : 'FAIL'}  ${r.id}  [${r.status}]  ${r.claim}`);
    console.log(`\n${results.filter((r) => r.holds).length}/${results.length} verdicts confirmed against the code.`);
    process.exitCode = results.every((r) => r.holds) ? 0 : 1;
  } else if (command === 'query') {
    console.log(JSON.stringify((await queryEntries({ text: term })).entries, null, 2));
  } else {
    const { summary } = await exportHandover();
    fs.writeFileSync(MARKDOWN, summary);
    console.log(summary);
  }
}
