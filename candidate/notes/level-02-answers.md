# Level 2 answers

1. **Black box design:** `handover.json` (claims, status, sources) plus `store.js`, which attaches an executable probe to every claim and exports `handover.md`. A note can go stale silently; `store.js verify` shows when one no longer matches the code.

2. **Contradictions caught:** "Never exceed speedScale 0.80" is false: the limit is 1.0 (`packages/robot-model/index.js`; 1.0 accepted, 1.01 rejected). "Rewrite the IK solver" is false: REC-06 shows a gripper slip with dXY = 9.4 mm, and retrying succeeds. REC-03 is also only partly true: `tools.solveIK` seeds from the current joints, not home.

3. **Hypothesis and result:** the bottleneck was taking the first route found at reduced speed. Choosing the fastest of several routes and wrist angles cut average sim time from 7.89 s to 5.95 s (-24.6%) and joint movement from 11.49 to 9.53 rad (-17.1%).

4. **Trade-offs and continuity:** higher speed and a lower hover reduce real-world slack; the 8 mm planning margin stays, with 0 mm as a logged fallback. A fresh AI given only `handover.md` answered the speed, barrier, slip, file and first-command questions correctly, and flagged a missing goal, state and retry limit, which I then added.
