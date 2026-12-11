# Level 3 answers

1. **Hybrid architecture:** the model runs in a background thread, only at start-up and after the target has been lost for 15 frames (at least 1.5 s apart). On the synthetic test clip the local loop averaged about 5 ms per frame; measure again on real footage.

2. **Mask processing:** elliptical open then close, then the best connected component by colour similarity, size and continuity. Centroid and principal-axis angle come from image moments, plus a min-area rectangle. On a synthetic rotated shape the errors were 0.7 px, 0.01 degrees and 1.1% area.

3. **Failure and re-acquisition:** candidates that fail the appearance, size or jump gates are rejected, so the output is an empty mask rather than a guess. After 5 misses re-entry is allowed anywhere; after 15 the model is asked again.

4. **Live API readiness:** copy `.env.example` to `.env`, fill in the three values, run `python runner.py --prompt "..." --video file.mp4` (or `--live 0`). Hard cases: object coloured like its background, strong lighting changes, and identical look-alike objects.
