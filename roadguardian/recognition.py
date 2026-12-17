"""Offline rider classification and plate suggestions. Original crops stay in memory."""

import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from .phase2_models import MODEL_DIR, OCR, PLATE, RIDER
from .vision import configure_ultralytics

# Only the standard state/district/series/number format is supported for now.
REGISTRATION = re.compile(r"[A-Z]{2}[0-9]{1,2}[A-Z]{1,3}[0-9]{4}")


@lru_cache(maxsize=2)
def detector(path):
    import onnxruntime as ort

    if not path.is_file():
        raise ValueError(f"Missing {path}. Run python -m roadguardian.phase2_models.")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def boxes(path, image, threshold):
    """Undo centered letterboxing for the two pinned ONNX export formats."""
    model = detector(path)
    input_layer = model.get_inputs()[0]
    size = input_layer.shape[-1]
    h, w = image.shape[:2]
    ratio = size / max(w, h)
    rw, rh = max(1, round(w * ratio)), max(1, round(h * ratio))
    dx, dy = (size - rw) // 2, (size - rh) // 2
    padded = np.full((size, size, 3), 114, np.uint8)
    padded[dy : dy + rh, dx : dx + rw] = cv2.resize(image, (rw, rh))
    blob = cv2.dnn.blobFromImage(padded, 1 / 255, swapRB=True)
    output = model.run(None, {input_layer.name: blob})[0][0]
    if path == PLATE:
        # YOLOv8 one-class export. OCR uses the best localization only.
        x, y, width, height, score = output[:, output[4].argmax()]
        rows = [[x - width / 2, y - height / 2, x + width / 2, y + height / 2, score, 0]]
    else:
        # End-to-end rider export already supplies filtered xyxy boxes.
        rows = output[output[:, 4] >= threshold]
    for x1, y1, x2, y2, confidence, label in rows:
        if confidence < threshold:
            continue
        left, top = max(0, round((x1 - dx) / ratio)), max(0, round((y1 - dy) / ratio))
        right, bottom = min(w, round((x2 - dx) / ratio)), min(h, round((y2 - dy) / ratio))
        if right > left and bottom > top:
            yield int(label), float(confidence), (left, top, right, bottom)


@lru_cache(maxsize=1)
def person_model():
    import tomllib

    import torch

    from .tracking import CONFIG

    configure_ultralytics()
    from ultralytics import YOLO

    torch.set_num_threads(1)
    weights = Path(tomllib.loads(CONFIG.read_text())["detector"]["weights"])
    if not weights.is_file():
        raise ValueError("Local vehicle weights required.")
    model = YOLO(str(weights))
    if model.names.get(0) != "person":
        raise ValueError("Rider association requires COCO person detection.")
    return model


def riders(image, motorcycles):
    """One-to-one matching using overlap and centre distance in bike coordinates."""
    result = person_model().predict(
        image, classes=[0], device="cpu", conf=0.35, save=False, verbose=False
    )[0]
    people = result.boxes.xyxy.cpu().numpy().round().astype(int).tolist()
    pairs = []
    for bike in motorcycles:
        x, y, x2, y2 = bike["box"]
        w, h = x2 - x, y2 - y
        if w < 22 or h < 28:
            continue
        for i, (l, t, r, b) in enumerate(people):
            distance = abs((l + r - x - x2) / 2) / w
            overlap = max(0, min(r, x2) - max(l, x)) / w
            if (
                distance < 0.55
                and overlap >= 0.25
                and y - 1.8 * h < t < y + 0.3 * h
                and y + 0.12 * h < b < y2 + 0.4 * h
            ):
                pairs.append((distance - 0.3 * overlap, bike["id"], i))
    matches = {}
    used = set()
    for _, tid, i in sorted(pairs):
        if tid not in matches and i not in used:
            matches[tid] = people[i]
            used.add(i)
    return matches


def classify(image, motorcycle, person):
    if person is None:
        return "uncertain", 0.0
    l, t, r, b = person
    x, y, x2, y2 = motorcycle
    left, top = max(0, int(min(x, l) - 8)), max(0, int(min(y, t) - 12))
    crop = image[top : int(max(y2, b) + 6), left : int(max(x2, r) + 6)]
    predictions = []
    for label, score, (x1, y1, x2, y2) in boxes(RIDER, crop, 0.55):
        cx, cy = (x1 + x2) / 2 + left, (y1 + y2) / 2 + top
        if label in (0, 1) and l <= cx <= r and t - 8 <= cy <= t + 0.43 * (b - t):
            predictions.append((label, score))
    if len(predictions) != 1:
        return "uncertain", 0.0
    label, score = predictions[0]
    return ("helmet" if label == 0 else "no_helmet"), score


@lru_cache(maxsize=1)
def reader():
    if not OCR.is_file():
        raise ValueError("EasyOCR English weights are missing.")
    # Keep the EasyOCR wheel separate to preserve the desktop OpenCV backend.
    extra = str(Path(sys.prefix) / "ocr")
    if extra not in sys.path:
        sys.path.append(extra)
    try:
        import easyocr
        import torch
    except ImportError as exc:
        raise ValueError("Install the isolated EasyOCR wheel as described in README.md.") from exc
    # Short OCR sequences were much slower with several competing CPU workers.
    torch.set_num_threads(1)
    return easyocr.Reader(
        ["en"],
        gpu=False,
        detector=False,
        download_enabled=False,
        model_storage_directory=str(MODEL_DIR),
        user_network_directory="work/easyocr",
        verbose=False,
    )


def recognize_plate(crop):
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4)).apply(gray)
    results = reader().recognize(gray, allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", detail=1)
    if not results:
        return None
    _, text, confidence = results[0]
    text = re.sub("[^A-Z0-9]", "", text.upper())
    return text if confidence >= 0.45 and 6 <= len(text) <= 12 else None


def consensus(readings):
    valid = Counter(value for value in readings if value)
    if not valid:
        return None
    text, count = valid.most_common(1)[0]
    if count < 2 or count * 2 <= sum(valid.values()) or not REGISTRATION.fullmatch(text):
        return None
    return text


def plate_suggestion(path, frames, track_id, index):
    from contextlib import closing

    from .vision import Video

    votes = []
    located = 0
    with closing(Video(path)) as video:
        for pos in range(index - 4, min(len(frames), index + 5), 2):
            if pos < 0:
                continue
            track = next((t for t in frames[pos]["tracks"] if t["id"] == track_id), None)
            if not track:
                continue
            if not video.capture.set(cv2.CAP_PROP_POS_FRAMES, pos):
                continue
            ok, image = video.capture.read()
            if not ok:
                continue
            x, y, x2, y2 = map(round, track["box"])
            vehicle = image[y:y2, x:x2]
            if min(vehicle.shape[:2]) < 24:
                continue
            for _, _, (l, t, r, b) in boxes(PLATE, vehicle, 0.45):
                if r - l < 28 or b - t < 9:
                    continue
                located += 1
                votes.append(recognize_plate(vehicle[t:b, l:r]))
    return {
        "suggestion": consensus(votes),
        "localized": located,
        "readings": sum(bool(v) for v in votes),
    }
