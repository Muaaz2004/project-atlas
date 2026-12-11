# ATLAS-6R Cell 04 - Shift Handover
Updated 2026-12-11. Re-check with `node candidate/black-box/store.js verify`.

## Start here
- Mission: move Energy Module EM-01 from Station A to Station B with no collisions or limit violations.
- State on 2026-12-11: Level 1 and Level 2 local validators pass.
- Run every command from the repository root.
- Grasp is tried up to 4 times; if all fail the mission aborts and says so in the flight log (printed to the console).
- Station shifts and obstacles need no code change: the controller reads the live scan.
- MC-412 and REC-xx are record IDs for the files in assessment/level-02/shift-records/.

## Verified facts
- **F-01** speedScale may be anything from 0.05 to 1.0.
  - Source: packages/robot-model/index.js, REC-02
- **F-05** First grasp can slip; opening and closing again succeeds.
  - Source: MC-412, REC-06, packages/simulation-engine/index.js
- **F-08** Wrist-to-TCP offset dTool is 0.14 m.
  - Source: 01_shift_alpha_log.md, packages/robot-model/index.js
- **F-09** Grasp capture radius is 32 mm XY; releasing more than 45 mm above the surface is a violation.
  - Source: MC-412, 01_shift_alpha_log.md, packages/simulation-engine/index.js
- **F-10** Sensor noise affects only UNHELD objects; a held object reports its exact pose.
  - Truth: This is what lets the controller cancel noise after grasping.
  - Source: MC-412, packages/simulation-engine/index.js

## FALSE claims - do not repeat
- **F-02** Never set speedScale above 0.80.
  - Truth: REC-02 only showed 1.2 is rejected. The limit is 1.0, and 1.0 is accepted.
  - Source: REC-02, REC-05
- **F-04** The Station A grasp failure was IK inaccuracy; rewrite the IK solver.
  - Truth: It was GRIPPER_SLIP_FAULT. REC-06 shows dXY = 9.4 mm, well inside the 32 mm capture radius.
  - Source: 05_shift_beta_contradiction.md, REC-06

## Outdated claims
- **F-03** baffle_main is 0.28 m, so TCP z = 0.36 m clears any central barrier.
  - Truth: The barrier is 0.42 m, and unseen layouts differ. Plan from the live scan, never a fixed height.
  - Source: 01_shift_alpha_log.md, MC-412
- **F-06** Slip detection and retry are NOT YET IMPLEMENTED in the controller.
  - Truth: Implemented in candidate/strategies/grasp.js.
  - Source: MC-412, 07_open_questions.md

## Partly true
- **F-07** Without seedJoints, solveIK defaults to the home pose.
  - Truth: True for the raw kinematics function only. tools.solveIK, which the controller calls, seeds with the CURRENT joints.
  - Source: REC-03, packages/kinematics/index.js, packages/robot-tools/index.js

## What changed in the workcell
- MC-412: baffle_main upgraded 0.28 m -> 0.42 m; Station B shifted +40 mm in +Y; unheld-object scans now noisy.
- Gripper can slip on the first attempt (hardware swap pending), so software must verify every grasp.

## Code that matters
- `candidate/controller/missionController.js`: Orchestrator: sense, pick, calibrate, place, verify
- `candidate/strategies/motion.js`: Chooses wrist angle and posture, rehearses descent, executes
- `candidate/strategies/planner.js`: Time-optimising RRT-Connect + smoothing
- `candidate/strategies/grasp.js`: Verified pick with retry, grip-offset calibration
- `packages/`: PROTECTED simulator core - read, never edit

## Next actions
- Run `node candidate/black-box/store.js verify` before trusting this file.
- Run `node candidate/experiments/stress_test.js` after any controller change.
- Open risk: layouts with very narrow gaps may exhaust the planner's iteration budget.
- Open risk: the 8 mm planning margin is dropped to 0 mm if no route exists with it; check the flight log.
