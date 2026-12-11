/** Grasp skill: never assume a grip worked, and measure how the box actually sits. */
export function pickWithVerification(tools, motion, recorder, objectId, maxAttempts = 4) {
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const seen = tools.getObjectPose(objectId).data; // may be noisy
    const { yaw } = motion.reach(seen.position, seen.yaw, 'approach-pick');
    const grip = tools.closeGripper();
    if (grip.ok && tools.inspectGripper().data.holdingObjectId === objectId) {
      recorder.log('grasp', `confirmed on attempt ${attempt}`);
      return { yaw, attempts: attempt };
    }
    recorder.log('grasp', `attempt ${attempt} failed (${grip.code}); opening and retrying`);
    tools.openGripper();
  }
  return null;
}

/**
 * A held object reports its exact pose, so the TCP-to-box offset can be measured.
 * The offset is stored in the gripper's own frame, so it stays right when the wrist turns.
 */
export function measureGripOffset(tools, recorder, objectId) {
  const { position: tcp, orientation } = tools.getEndEffectorPose().data;
  const exact = tools.getObjectPose(objectId).data.position;
  const world = exact.map((v, i) => v - tcp[i]);
  const R = orientation.rotationMatrix;
  const local = [0, 1, 2].map((col) => R[0][col] * world[0] + R[1][col] * world[1] + R[2][col] * world[2]);
  recorder.log('calibrate', `grip off-centre by ${(Math.hypot(world[0], world[1]) * 1000).toFixed(1)} mm; drop point corrected`);

  /** Where the TCP must be so that the BOX lands on `goal`, for gripper rotation R2. */
  const aimFor = (goal) => (R2) => goal.map((v, i) => v - R2[i].reduce((s, r, k) => s + r * local[k], 0));
  return { tcp, aimFor };
}
