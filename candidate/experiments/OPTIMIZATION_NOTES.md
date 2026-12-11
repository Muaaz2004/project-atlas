# Level 2 optimisation

**Bottleneck:** the Level 1 controller took the first route it found, at 0.9 speed (0.5 for straight lines), with a 100 mm hover.

**Hypothesis:** scoring several routes and wrist angles by predicted execution time, using speed 1.0 and a 70 mm hover, will cut cycle time without collisions.

**Measured** (6 scenarios, 2 seeds each, `baseline_metrics.json`):

| Metric (average) | Before | After | Change |
|---|---|---|---|
| Sim time (s) | 7.89 | 5.95 | -24.6% |
| Joint movement (rad) | 11.49 | 9.53 | -17.1% |
| TCP path (m) | 2.12 | 1.86 | -12.4% |
| Commands | 10.58 | 10.50 | -0.8% |

**Trade-off:** faster speed and a shorter hover leave less room for error on real hardware, and planning takes more computation.

**Bugs found by testing:** (1) turning the wrist between pick and place left the grip offset un-rotated (12.4 mm error); fixed by storing it in the gripper frame. (2) A random layout chose a posture whose final descent collided; the descent is now rehearsed first.
