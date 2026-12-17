"""Match the optional paramedic-vehicle model to existing ByteTrack identities."""

from collections import defaultdict, deque
from contextlib import closing
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from .dataset import checksum, fetch
from .vision import Video

MODEL = Path("weights/emergency.onnx")
URL = (
    "https://huggingface.co/manako/Detect-emergency-vehicles-detection/"
    "resolve/a307954c8d6b4c46da66e10ac5acecf7adeb4aca/weights.onnx"
)
DIGEST = "c92d820d112741e4d35b0c87b945cae14eb2464c2d885ae5b3cc02dd8e1f63ef"


@lru_cache
def load():
    import onnxruntime as ort

    if not MODEL.is_file() or checksum(MODEL) != DIGEST:
        raise ValueError("Install the verified model with python -m roadguardian.emergency.")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return ort.InferenceSession(str(MODEL), options, providers=["CPUExecutionProvider"])


def detections(image):
    model = load()
    h, w = image.shape[:2]
    scale = 640 / max(h, w)
    rw, rh = round(w * scale), round(h * scale)
    dx, dy = (640 - rw) // 2, (640 - rh) // 2
    padded = np.full((640, 640, 3), 114, np.uint8)
    padded[dy : dy + rh, dx : dx + rw] = cv2.resize(image, (rw, rh))
    batch = cv2.dnn.blobFromImage(padded, 1 / 255, swapRB=True)
    data = model.run(None, {model.get_inputs()[0].name: batch})[0][0]
    # Pinned export has three class channels, paramedic vehicle first.
    candidates = data[:, (data[4] >= 0.55) & (data[4:7].argmax(axis=0) == 0)].T
    boxes = []
    scores = []
    for x, y, width, height, score, _, _ in candidates:
        boxes.append(
            [
                (float(x - width / 2) - dx) / scale,
                (float(y - height / 2) - dy) / scale,
                float(width) / scale,
                float(height) / scale,
            ]
        )
        scores.append(float(score))
    for i in cv2.dnn.NMSBoxes(boxes, scores, 0.54, 0.45):
        x, y, w, h = boxes[i]
        yield x, y, x + w, y + h


def overlap(a, b):
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    union = sum((x2 - x1) * (y2 - y1) for x1, y1, x2, y2 in (a, b)) - width * height
    return width * height / union if union else 0


def identify(path, log):
    votes = defaultdict(lambda: deque(maxlen=3))
    matches = {}
    step = max(1, round(log["fps"] / 4))
    load()
    with closing(Video(path)) as video:
        for i, (_, image) in enumerate(video.frames()):
            if i % step:
                continue
            frame = log["frames"][i]
            tracks = [t for t in frame["tracks"] if t["label"] != "motorcycle"]
            if not tracks:
                continue
            matched = set()
            for box in detections(image):
                best = max(tracks, key=lambda t: overlap(t["box"], box))
                if overlap(best["box"], box) >= 0.45:
                    matched.add(best["id"])
            for tid in matched:
                votes[tid].append(frame["time"])
                if len(votes[tid]) == 3 and frame["time"] - votes[tid][0] <= 1:
                    matches.setdefault(tid, i)
    return matches


if __name__ == "__main__":
    fetch(URL, MODEL, DIGEST)
    load()
    print("Verified local paramedic-vehicle detector.")
