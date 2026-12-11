"""
python runner.py --prompt "the red mug" --video clip.mp4
python runner.py --prompt "the red mug" --live 0            (webcam)
python runner.py --prompt "the red mug" --live frames_dir/  or an http/rtsp URL
"""
import argparse
import json
import math
import time
from pathlib import Path

import cv2
import numpy as np

from grounder import AsyncGrounding, MockGrounder, VisionGrounder
from pipeline import Pipeline

COLOURS = {"TRACKING": (80, 220, 80), "REACQUIRING": (0, 190, 255), "LOST": (60, 60, 240)}


def draw(frame, mask, result, prompt, calls):
    out = frame.copy()
    colour = COLOURS[result["status"]]
    if mask is not None:
        out[mask > 0] = (0.55 * out[mask > 0] + 0.45 * np.array(colour)).astype(np.uint8)
        cv2.drawContours(out, cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], -1, colour, 2)
        centre = tuple(int(v) for v in result["centroid_px"])
        angle = math.radians(result["orientation_deg"])
        tip = (int(centre[0] + 55 * math.cos(angle)), int(centre[1] + 55 * math.sin(angle)))
        cv2.drawMarker(out, centre, (255, 255, 255), cv2.MARKER_CROSS, 16, 2)
        cv2.arrowedLine(out, centre, tip, (255, 255, 255), 2, tipLength=0.25)
    cv2.rectangle(out, (0, 0), (out.shape[1], 54), (25, 25, 25), -1)
    cv2.putText(out, result["status"], (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.65, colour, 2)
    info = f'{result["fps_instant"]:.0f} FPS | area {result["area_pct"]:.1f}% | model calls {calls}'
    cv2.putText(out, info, (170, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (235, 235, 235), 1)
    cv2.putText(out, f'"{prompt}"', (10, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
    return out


def frames(args):
    """Yield (frame, timestamp_ms) from a video file, a folder of images, a webcam or a stream URL."""
    if args.live and Path(args.live).is_dir():
        for i, path in enumerate(sorted(Path(args.live).iterdir())):
            image = cv2.imread(str(path))
            if image is not None:
                yield image, i * 1000 / 30
        return
    source = args.video or (int(args.live) if args.live.isdigit() else args.live)
    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        raise SystemExit(f"Cannot open {source}")
    fps = capture.get(cv2.CAP_PROP_FPS) or 30
    start, i = time.monotonic(), 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if args.video:  # play files at real speed so model latency behaves as it would live
            time.sleep(max(0, i / fps - (time.monotonic() - start)))
            yield frame, i * 1000 / fps
        else:
            yield frame, (time.monotonic() - start) * 1000
        i += 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--video")
    group.add_argument("--live")
    parser.add_argument("--out", default=str(Path(__file__).with_name("out")))
    parser.add_argument("--mock-box", help="x,y,w,h in the working frame: offline mode, no API")
    parser.add_argument("--show", action="store_true", help="live preview window (q quits)")
    args = parser.parse_args()

    grounder = MockGrounder([int(v) for v in args.mock_box.split(",")]) if args.mock_box else VisionGrounder()
    grounding = AsyncGrounding(grounder, args.prompt)
    pipeline = Pipeline(grounding)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    writer, latencies, reported = None, [], None

    with open(out_dir / "tracks.jsonl", "w") as log:
        for frame, timestamp in frames(args):
            result, small = pipeline.process_frame(frame, timestamp)
            latencies.append(result["latency_ms"])
            log.write(json.dumps(result) + "\n")
            view = draw(small, pipeline.mask, result, args.prompt, grounding.calls)
            if writer is None:
                size = (view.shape[1], view.shape[0])
                writer = cv2.VideoWriter(str(out_dir / "annotated.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 30, size)
            writer.write(view)
            if grounding.error and grounding.error != reported:
                reported = grounding.error
                print(f"grounding error (video keeps running): {reported}")
            if args.show:
                cv2.imshow("ATLAS vision", view)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    if writer:
        writer.release()
    if latencies:
        print(f"frames={len(latencies)} avg={np.mean(latencies):.1f}ms p95={np.percentile(latencies, 95):.1f}ms "
              f"model_calls={grounding.calls} output={out_dir}")


if __name__ == "__main__":
    main()
