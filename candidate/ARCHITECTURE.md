# Project ATLAS: architecture

**Design principle: trust nothing, verify everything.** Grips, routes, handover notes and vision locks are all checked before they are relied on.

## Robot (Levels 1-2)

```mermaid
flowchart LR
  S[Sense<br/>live scan] --> P[Pick<br/>verify grip, retry]
  P --> C[Calibrate<br/>measure grip offset]
  C --> D[Place<br/>aim the box, not the gripper]
  D --> V[Verify<br/>mission status]
  P -.-> M[Motion skill] -.-> R[Planner<br/>RRT-Connect + smoothing]
  D -.-> M
  P & C & D --> F[(Flight log)]
```

| Layer | File | Responsibility |
|---|---|---|
| Orchestrator | `controller/missionController.js` | Order of the mission only |
| Skills | `strategies/motion.js`, `strategies/grasp.js` | Move safely; grip reliably |
| Planning | `strategies/planner.js` | Fastest collision-free joint path |
| Observability | `strategies/flightRecorder.js` | Why each decision was made |
| Memory | `black-box/` | Handover whose claims re-test themselves |

## Vision (Level 3): slow brain, fast eyes

```mermaid
flowchart LR
  F[Frame] --> T[Fast tracker<br/>every frame] --> K[Clean mask] --> G[Geometry] --> O[tracks.jsonl + overlay]
  F -. only at start or when lost .-> A[Async grounder<br/>VLM/LLM] -. box .-> L[GrabCut + colour model] -.-> T
```

## Key decisions

| Decision | Why | Trade-off |
|---|---|---|
| Plan in joint space, score by predicted seconds | The slowest motor sets the move time | More planning computation |
| 8 mm planning margin, 0 mm only as fallback | Clearance without losing feasible routes | Tight layouts run closer to obstacles |
| Rehearse the descent before choosing a posture | Avoids committing to a dead end | Extra collision checks |
| Calibrate from the held box | Cancels sensor noise exactly in this simulator | A real robot would need a second sensor for this |
| Colour-based tracker, not a neural network | Runs on any CPU with no model download | Struggles when object and background share colours |
