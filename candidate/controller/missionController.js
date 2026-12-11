/**
 * ATLAS-6R mission controller: SENSE -> PICK -> CALIBRATE -> PLACE -> VERIFY.
 * This file only orchestrates; each skill lives in candidate/strategies/.
 * Architecture: candidate/ARCHITECTURE.md
 */
import { createFlightRecorder } from '../strategies/flightRecorder.js';
import { createMotion } from '../strategies/motion.js';
import { pickWithVerification, measureGripOffset } from '../strategies/grasp.js';

export async function runMission(tools, context = {}) {
  const recorder = createFlightRecorder(tools);
  const motion = createMotion(tools, recorder);
  const finish = () => ({
    controller: 'verify-and-correct',
    seed: context.seed,
    flightLog: recorder.entries,
    missionStatus: tools.getMissionStatus().data,
  });

  // SENSE
  const env = tools.scanEnvironment().data;
  const dest = env.destination;
  const id = dest.targetObjectId;
  recorder.log('sense', `${env.obstacles.length} obstacle(s), sensor noise ${env.sensorModel.noiseEnabled ? 'ON' : 'off'}`);

  // PICK
  const grasp = pickWithVerification(tools, motion, recorder, id);
  if (!grasp) {
    recorder.log('abort', 'could not secure the module');
    return finish();
  }

  // CALIBRATE
  const { aimFor, tcp } = measureGripOffset(tools, recorder, id);
  motion.lift(tcp, grasp.yaw);

  // PLACE: aim the module (not the gripper) at the target, 3 mm above rest.
  const goal = [dest.position[0], dest.position[1], dest.position[2] + 0.003];
  const { yaw, target } = motion.reach(goal, grasp.yaw, 'approach-place', aimFor(goal));
  const release = tools.openGripper();
  recorder.log('release', release.ok ? 'module released' : release.message);
  motion.lift(target, yaw);

  // VERIFY
  const status = tools.getMissionStatus().data;
  recorder.log('verify', `${status.reason} placement error ${(status.placementError.xy * 1000).toFixed(2)} mm`);
  return finish();
}

export default runMission;
