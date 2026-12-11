"""Slow brain: turns a plain-English description into a box. Runs in a background thread."""
import base64, json, os, re, threading, time, urllib.request
from pathlib import Path

import cv2

PROMPT = (
    'Find the single object matching this description: "{d}". '
    'Reply with JSON only: {{"found": true, "bbox": [x1, y1, x2, y2]}} using coordinates from 0 to 1000 '
    'relative to image width and height. Box the object tightly. '
    'If it is not clearly visible, reply {{"found": false}}. Never guess.'
)


def load_env(path=Path(__file__).with_name(".env")):
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"'))


def parse_box(text, width, height):
    """Extract {found, bbox} from model text and convert to pixel [x, y, w, h]."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
        if not data.get("found"):
            return None
        x1, y1, x2, y2 = (float(v) for v in data["bbox"])
    except (ValueError, KeyError, TypeError):
        return None
    x1, x2 = sorted((max(0, min(1000, x1)), max(0, min(1000, x2))))
    y1, y2 = sorted((max(0, min(1000, y1)), max(0, min(1000, y2))))
    box = [int(x1 * width / 1000), int(y1 * height / 1000), int((x2 - x1) * width / 1000), int((y2 - y1) * height / 1000)]
    return box if box[2] >= 4 and box[3] >= 4 else None


class VisionGrounder:
    """Calls an OpenAI-compatible chat endpoint or the Gemini REST API, chosen by VISION_API_URL."""

    def __init__(self):
        load_env()
        self.url = os.environ.get("VISION_API_URL", "")
        self.key = os.environ.get("VISION_API_KEY", "")
        self.model = os.environ.get("VISION_MODEL", "")
        if not (self.url and self.key and self.model):
            raise SystemExit("Set VISION_API_URL, VISION_API_KEY and VISION_MODEL (see .env.example), or use --mock-box.")

    def locate(self, frame, description):
        height, width = frame.shape[:2]
        image = base64.b64encode(cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])[1]).decode()
        text = PROMPT.format(d=description)
        if "generativelanguage" in self.url:
            url = f"{self.url.rstrip('/')}/models/{self.model}:generateContent"
            headers = {"x-goog-api-key": self.key}
            body = {"contents": [{"parts": [{"text": text}, {"inline_data": {"mime_type": "image/jpeg", "data": image}}]}]}
        else:
            url = self.url if self.url.endswith("/chat/completions") else f"{self.url.rstrip('/')}/chat/completions"
            headers = {"Authorization": f"Bearer {self.key}"}
            body = {"model": self.model, "messages": [{"role": "user", "content": [
                {"type": "text", "text": text},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image}"}}]}]}
        request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
        with urllib.request.urlopen(request, timeout=30) as response:
            reply = json.load(response)
        if "candidates" in reply:
            answer = "".join(p.get("text", "") for p in reply["candidates"][0]["content"]["parts"])
        else:
            answer = reply["choices"][0]["message"]["content"]
        return parse_box(answer, width, height)


class MockGrounder:
    """Offline stand-in: returns one fixed box, once, after a simulated network delay."""

    def __init__(self, box, delay=0.3):
        self.box, self.delay, self.used = box, delay, False

    def locate(self, frame, description):
        time.sleep(self.delay)
        if self.used:
            return None
        self.used = True
        return list(self.box)


class AsyncGrounding:
    """One request in flight at a time; the frame loop only ever polls."""

    def __init__(self, grounder, description, min_interval=1.5):
        self.grounder, self.description, self.min_interval = grounder, description, min_interval
        self.calls, self.error = 0, None
        self._thread, self._result, self._last = None, None, 0.0

    def request(self, frame):
        busy = self._thread and self._thread.is_alive()
        if busy or self._result or time.monotonic() - self._last < self.min_interval:
            return
        self._last = time.monotonic()
        self.calls += 1
        self._thread = threading.Thread(target=self._work, args=(frame.copy(),), daemon=True)
        self._thread.start()

    def _work(self, frame):
        try:
            self._result = (frame, self.grounder.locate(frame, self.description), time.monotonic())
            self.error = None
        except Exception as exc:  # a failed call must never stop the video loop
            self.error = str(exc)

    def poll(self):
        result, self._result = self._result, None
        return result

    def wait(self):
        if self._thread:
            self._thread.join()
