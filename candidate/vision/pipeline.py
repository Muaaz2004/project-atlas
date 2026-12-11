"""One entry point for files and live streams: process_frame(frame, timestamp_ms) -> result."""
import math
import time

import cv2

from segmenter_tracker import Tracker, geometry


class Pipeline:
    def __init__(self, grounding, width=640):
        self.grounding, self.width = grounding, width
        self.tracker = Tracker()
        self.frame_idx, self.lost_frames, self.previous = 0, 0, None
        self.synced_at, self.mask = None, None

    def process_frame(self, frame, timestamp_ms):
        started = time.perf_counter()
        if frame.shape[1] > self.width:
            frame = cv2.resize(frame, (self.width, round(frame.shape[0] * self.width / frame.shape[1])))

        answer = self.grounding.poll()
        if answer:
            seen_frame, box, at = answer
            # Learn from the frame the model actually saw. A fresh lock only replaces a lost or old one.
            if box and self.tracker.learn(seen_frame, box):
                self.synced_at = at

        self.mask = self.tracker.segment(frame)
        measured = geometry(self.mask) if self.mask is not None else None

        if measured:
            status, self.lost_frames = "TRACKING", 0
        else:
            self.lost_frames += 1
            status = "REACQUIRING" if self.synced_at and self.lost_frames <= 15 else "LOST"
        # Ask the slow model only when we need it: at start-up, or after losing the target.
        if self.tracker.model is None or self.lost_frames > 15:
            self.grounding.request(frame)

        velocity = None
        if measured and self.previous:
            dx = measured["centroid_px"][0] - self.previous[0]
            dy = measured["centroid_px"][1] - self.previous[1]
            velocity = [round(dx, 2), round(dy, 2), round(math.hypot(dx, dy), 2)]
        self.previous = measured["centroid_px"] if measured else None

        elapsed = time.perf_counter() - started
        result = {
            "frame_idx": self.frame_idx, "timestamp_ms": round(timestamp_ms, 1), "status": status,
            "centroid_px": None, "centroid_norm": None, "bbox": None, "oriented_bbox": None,
            "orientation_deg": None, "area_px": 0, "area_pct": 0.0,
            **(measured or {}),
            "velocity_px_per_frame": velocity,
            "fps_instant": round(1 / max(elapsed, 1e-6), 1),
            "latency_ms": round(elapsed * 1000, 2),
            "vlm_sync_age_ms": round((time.monotonic() - self.synced_at) * 1000) if self.synced_at else None,
        }
        self.frame_idx += 1
        return result, frame
