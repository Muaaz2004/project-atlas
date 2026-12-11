"""Verification: mask geometry against ground truth, LOST/re-acquire behaviour, and CPU speed."""
import json
from pathlib import Path

import cv2
import numpy as np

from grounder import AsyncGrounding, MockGrounder, parse_box
from pipeline import Pipeline
from runner import draw
from segmenter_tracker import clean_mask, geometry

OUT = Path(__file__).with_name("out")


def test_geometry():
    mask = np.zeros((480, 640), np.uint8)
    box = cv2.boxPoints(((320, 240), (200, 80), 30)).astype(np.int32)
    cv2.fillPoly(mask, [box], 255)
    mask[10, 10] = 255  # speckle that cleaning must remove
    g = geometry(clean_mask(mask))
    errors = {
        "centroid_px": float(np.hypot(g["centroid_px"][0] - 320, g["centroid_px"][1] - 240)),
        "angle_deg": abs(g["orientation_deg"] - 30),
        "area_pct": abs(g["area_px"] - 16000) / 160,
    }
    assert errors["centroid_px"] < 1 and errors["angle_deg"] < 1 and errors["area_pct"] < 3, errors
    return errors


def test_parser():
    assert parse_box('```json\n{"found": true, "bbox": [100, 200, 500, 600]}\n```', 640, 480) == [64, 96, 256, 192]
    assert parse_box('{"found": false}', 640, 480) is None
    assert parse_box("I think it is on the left", 640, 480) is None


def scene(i, background):
    """A rotating red box that moves, leaves the view (frames 90-149), then returns elsewhere."""
    frame = background.copy()
    cv2.circle(frame, (520, 380), 45, (200, 120, 40), -1)  # blue distractor
    if i < 90 or i >= 150:
        centre = (120 + 3 * i, 200) if i < 90 else (500 - 2 * (i - 150), 150)
        box = cv2.boxPoints((centre, (110, 55), (i * 1.5) % 180)).astype(np.int32)
        cv2.fillPoly(frame, [box], (30, 30, 210))
    return frame


def test_sequence():
    background = np.random.default_rng(7).integers(60, 170, (480, 640, 1), np.uint8).repeat(3, axis=2)
    grounder = MockGrounder([62, 170, 116, 62], delay=0.05)
    grounding = AsyncGrounding(grounder, "the red box", min_interval=0)
    pipeline = Pipeline(grounding)
    OUT.mkdir(exist_ok=True)
    writer = cv2.VideoWriter(str(OUT / "annotated.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 30, (640, 480))
    results = []
    with open(OUT / "tracks.jsonl", "w") as log:
        for i in range(240):
            result, small = pipeline.process_frame(scene(i, background), i * 1000 / 30)
            if i == 0:
                grounding.wait()  # let the first (slow) lock arrive
            results.append(result)
            log.write(json.dumps(result) + "\n")
            view = draw(small, pipeline.mask, result, "the red box", grounding.calls)
            writer.write(view)
            if i == 45:
                cv2.imwrite(str(OUT / "sample.png"), view)
    writer.release()
    states = [r["status"] for r in results]
    assert states[1:90].count("TRACKING") >= 88, "should track while visible"
    assert all(s != "TRACKING" and r["area_px"] == 0 for s, r in zip(states[90:150], results[90:150])), "no hallucinated mask"
    assert {"REACQUIRING", "LOST"} <= set(states[90:150])
    assert states[150:].count("TRACKING") >= 88, "should re-acquire"
    latency = np.array([r["latency_ms"] for r in results[1:]])
    return {"frames": len(results), "avg_ms": float(latency.mean()), "p95_ms": float(np.percentile(latency, 95)),
            "fps": float(1000 / latency.mean())}


if __name__ == "__main__":
    report = {"geometry_error": test_geometry()}
    test_parser()
    report["sequence"] = test_sequence()
    assert report["sequence"]["fps"] >= 15
    (OUT / "benchmark.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print("ALL VISION TESTS PASSED")
