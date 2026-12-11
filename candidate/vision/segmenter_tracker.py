"""Fast eyes: segments the target on every frame from its learned colours, and cleans the mask."""
import math

import cv2
import numpy as np

BINS = [30, 32, 8]
RANGES = [0, 180, 0, 256, 0, 256]


def back_project(hsv, model):
    """Per-pixel table lookup (cv2.calcBackProject gives zeros for 3 channels on some OpenCV builds)."""
    h = hsv[..., 0].astype(np.uint16) * BINS[0] // 180
    s = hsv[..., 1].astype(np.uint16) * BINS[1] // 256
    v = hsv[..., 2].astype(np.uint16) * BINS[2] // 256
    return model[h, s, v].astype(np.uint8)


def clean_mask(mask):
    """Morphological open then close, to remove speckle and fill pinholes."""
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)


def components(mask, min_area):
    count, labels, stats, centres = cv2.connectedComponentsWithStats(mask)
    return [((labels == i).astype(np.uint8) * 255, int(stats[i, cv2.CC_STAT_AREA]), centres[i])
            for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= min_area]


def geometry(mask):
    """Everything is measured from the binary mask, never copied from the model's box."""
    moments = cv2.moments(mask, binaryImage=True)
    if moments["m00"] == 0:
        return None
    height, width = mask.shape
    cx, cy = moments["m10"] / moments["m00"], moments["m01"] / moments["m00"]
    angle = 0.5 * math.atan2(2 * moments["mu11"], moments["mu20"] - moments["mu02"])
    contour = max(cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
    (ox, oy), (ow, oh), oa = cv2.minAreaRect(contour)
    area = int(moments["m00"])
    return {
        "centroid_px": [round(cx, 2), round(cy, 2)],
        "centroid_norm": [round(cx / width, 4), round(cy / height, 4)],
        "bbox": [int(v) for v in cv2.boundingRect(mask)],
        "oriented_bbox": [round(ox, 1), round(oy, 1), round(ow, 1), round(oh, 1), round(oa, 1)],
        "orientation_deg": round(math.degrees(angle), 2),
        "area_px": area,
        "area_pct": round(100 * area / (width * height), 3),
    }


class Tracker:
    """Colour back-projection with gates for appearance, size and sudden jumps."""

    def __init__(self):
        self.model = None
        self.reset_motion()

    def reset_motion(self):
        self.centre, self.area, self.misses = None, None, 0

    def learn(self, frame, box):
        """Cut the object out of the box with GrabCut, then learn which colours are special to it."""
        x, y, w, h = box
        height, width = frame.shape[:2]
        w, h = min(w, width - x), min(h, height - y)
        if w < 4 or h < 4:
            return False
        grab = np.zeros((height, width), np.uint8)
        try:
            cv2.grabCut(frame, grab, (x, y, w, h), np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_RECT)
        except cv2.error:
            return False
        fg = np.where((grab == cv2.GC_FGD) | (grab == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
        if cv2.countNonZero(fg) < 0.15 * w * h:  # GrabCut gave up: use the middle of the box
            fg[:] = 0
            cv2.ellipse(fg, (x + w // 2, y + h // 2), (w // 3, h // 3), 0, 0, 360, 255, -1)
        fg = clean_mask(fg)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        object_hist = cv2.calcHist([hsv], [0, 1, 2], fg, BINS, RANGES)
        scene_hist = cv2.calcHist([hsv], [0, 1, 2], cv2.bitwise_not(fg), BINS, RANGES)
        p_object = object_hist / max(object_hist.sum(), 1)
        p_scene = scene_hist / max(scene_hist.sum(), 1)
        # Probability a colour belongs to the object rather than to the background.
        self.model = (p_object / (p_object + p_scene + 1e-9)).astype(np.float32) * 255
        self.signature = cv2.normalize(object_hist, None, 1, 0, cv2.NORM_L1)
        self.reference_area = cv2.countNonZero(fg)
        self.reset_motion()
        return True

    def segment(self, frame):
        """Return a clean binary mask of the target, or None. Never invents one."""
        if self.model is None:
            return None
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        likelihood = back_project(hsv, self.model)
        mask = clean_mask(cv2.threshold(likelihood, 150, 255, cv2.THRESH_BINARY)[1])
        best, best_score = None, 0.0
        for blob, area, centre in components(mask, max(30, 0.2 * self.reference_area)):
            if not 0.2 <= area / self.reference_area <= 4.0:
                continue
            hist = cv2.normalize(cv2.calcHist([hsv], [0, 1, 2], blob, BINS, RANGES), None, 1, 0, cv2.NORM_L1)
            similarity = 1 - cv2.compareHist(self.signature, hist, cv2.HISTCMP_BHATTACHARYYA)
            if similarity < 0.35:
                continue
            score = similarity
            if self.centre is not None:  # prefer continuity; reject teleports
                jump = math.dist(centre, self.centre)
                if jump > 0.25 * math.hypot(*mask.shape) * (1 + self.misses):
                    continue
                score *= 1 / (1 + jump / 100)
            if score > best_score:
                best, best_score, best_centre, best_area = blob, score, centre, area
        if best is None:
            self.misses += 1
            if self.misses > 5:
                self.centre = None  # long absence: allow re-entry anywhere
            return None
        self.centre, self.area, self.misses = tuple(best_centre), best_area, 0
        return best
