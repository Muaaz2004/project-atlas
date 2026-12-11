/**
 * Stress test: every scenario over many seeds, plus randomly generated obstacle layouts.
 *   node candidate/experiments/stress_test.js [seeds] [randomLayouts]
 */
import fs from 'node:fs';
import { listScenarios, loadScenario, REPO_ROOT } from '../../cli/scenarios.js';
import { executeCandidateController } from '../../cli/runner.js';

const SEEDS = Number(process.argv[2] || 30);
const RANDOM = Number(process.argv[3] || 40);
console.log = ((log) => (...a) => { if (!String(a[0]).startsWith('[atlas')) log(...a); })(console.log);

async function run(scenario, seed) {
  const r = await executeCandidateController({ scenario, seed, repoRoot: REPO_ROOT });
  const s = r.missionStatus;
  return {
    ok: s.success && !r.runtimeError,
    reason: r.runtimeError?.message || s.reason,
    errorMm: (s.placementError?.xy ?? 0) * 1000,
    collisions: s.metrics.collisionCount,
  };
}
const summary = (runs) => ({
  passed: runs.filter((r) => r.ok).length,
  total: runs.length,
  collisions: runs.reduce((a, r) => a + r.collisions, 0),
  worstPlacementMm: Number(Math.max(0, ...runs.filter((r) => r.ok).map((r) => r.errorMm)).toFixed(3)),
});

const report = { seeds: SEEDS, scenarios: {}, random: null };
for (const { id, scenario } of listScenarios()) {
  const runs = [];
  for (let seed = 1; seed <= SEEDS; seed++) runs.push(await run(scenario, seed));
  report.scenarios[id] = summary(runs);
  console.log(id, report.scenarios[id]);
}

// Random layouts: shifted stations + two boxes/columns between them + noise + slip.
let s = 2026;
const rand = (lo, hi) => lo + ((s = (s * 48271) % 2147483647) / 2147483647) * (hi - lo);
const base = loadScenario('soak_test_fault');
const runs = [];
const failures = [];
for (let n = 0; n < RANDOM; n++) {
  const sc = structuredClone(base);
  sc.id = `random_${n}`;
  const move = [[rand(-0.04, 0.04), rand(-0.05, 0.05)], [rand(-0.04, 0.04), rand(-0.05, 0.05)]];
  sc.platforms.forEach((p, i) => { p.position[0] += move[i][0]; p.position[1] += move[i][1]; });
  sc.objects[0].position[0] += move[0][0];
  sc.objects[0].position[1] += move[0][1];
  sc.objects[0].yaw = rand(-0.7, 0.7);
  sc.destination.position[0] += move[1][0];
  sc.destination.position[1] += move[1][1];
  sc.obstacles = [0, 1].map((i) => {
    const h = rand(0.15, 0.5);
    return { id: `box_${i}`, type: 'box', position: [rand(0.3, 0.65), rand(-0.12, 0.12), h / 2], size: [rand(0.05, 0.25), rand(0.04, 0.1), h], yaw: rand(-0.5, 0.5) };
  });
  const r = await run(sc, n + 1);
  runs.push(r);
  if (!r.ok) failures.push({ layout: sc.id, reason: r.reason });
}
report.random = { ...summary(runs), failures };
console.log('random layouts', report.random);
fs.writeFileSync(new URL('./stress_report.json', import.meta.url), JSON.stringify(report, null, 2));
