# Level 1 answers

1. **Language and routing:** JavaScript (`js-module`). For each approach the controller solves IK for a hover pose above the target, then searches joint space with a small RRT-Connect planner that tests every segment with `checkCollision`, and removes needless detours. The final descent is a straight line. Nothing about obstacle positions is hardcoded.

2. **Rule that mattered most:** swept collision of every link and the carried box. Checking only the start and end poses is not enough, so every edge in the planner is a swept check, with an 8 mm safety margin that is dropped only if no route exists with it.

3. **Faults and noise:** every grasp is confirmed with `inspectGripper()`; on failure the gripper opens, the pose is re-read and the pick is retried (up to 4 times). Sensor noise applies only to unheld objects, so after grasping I read the module's exact pose, measure the grip offset and subtract it from the drop point.

4. **Custom scenario and verification:** `custom_double_barrier.json` has two staggered walls plus noise and gripper slip. A very narrow gap, or an enclosed station that cannot be reached from above, could still defeat the planner (limited iterations, top-down grasp only). Detail I verified myself: TODO
