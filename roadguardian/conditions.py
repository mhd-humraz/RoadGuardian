"""CPU comparison on identical video frames and in-memory training augmentation."""

import tomllib
from collections import Counter
from contextlib import closing
from pathlib import Path

import cv2
import numpy as np

from .core import CLASSES
from .tracking import CONFIG
from .vision import Video, configure_ultralytics


def enhance(image, condition):
    if condition == "rain":
        # Suppress thin streaks before a restrained local contrast adjustment.
        image = cv2.medianBlur(image, 3)
    elif condition == "low_light":
        table = np.round((np.arange(256) / 255) ** 0.62 * 255).astype(np.uint8)
        image = cv2.LUT(image, table)
    else:
        raise ValueError("Select rain or low light.")
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    lab[:, :, 0] = cv2.createCLAHE(clipLimit=1.6, tileGridSize=(8, 8)).apply(lab[:, :, 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def augment_training(image, split, seed):
    """Generate photometric variants only. Keep the source annotation geometry."""
    if split != "train":
        raise ValueError("Only training recordings can be augmented.")
    rng = np.random.default_rng(seed)
    h, w = image.shape[:2]
    dim = np.clip(image * rng.uniform(0.28, 0.58) + rng.normal(0, 4, image.shape), 0, 255).astype(
        np.uint8
    )
    overlay = image.copy()
    for _ in range(max(1, h * w // 650)):
        x, y = int(rng.integers(w)), int(rng.integers(h))
        cv2.line(overlay, (x, y), (x - 3, y + 12), (220, 225, 235), 1, cv2.LINE_AA)
    rain = cv2.addWeighted(image, 0.65, overlay, 0.35, 0)
    return {"rain": rain, "low_light": dim}


def compare(path, log, condition):
    configure_ultralytics()
    from ultralytics import YOLO

    cfg = tomllib.loads(CONFIG.read_text())["detector"]
    weights = Path(cfg["weights"])
    if not weights.is_file():
        raise ValueError("Install the local YOLOv8 vehicle model first.")
    # Detector only. Constructing ByteTrack here would reset its process-wide ID counter.
    model = YOLO(str(weights))
    classes = [i for i, label in model.names.items() if label in CLASSES]
    if len(classes) != len(CLASSES):
        raise ValueError("The model must cover all four traffic classes.")
    samples = min(8, len(log["frames"]))
    indices = np.linspace(0, len(log["frames"]) - 1, samples, dtype=int)
    counts = {key: Counter(dict.fromkeys(CLASSES, 0)) for key in ("baseline", "adapted")}
    with closing(Video(path)) as video:
        for index in indices:
            if not video.capture.set(cv2.CAP_PROP_POS_FRAMES, int(index)):
                raise ValueError("Cannot seek to a paired comparison frame.")
            ok, image = video.capture.read()
            if not ok:
                raise ValueError("Cannot decode comparison frame.")
            for key, frame in (("baseline", image), ("adapted", enhance(image, condition))):
                result = model.predict(
                    frame,
                    classes=classes,
                    device="cpu",
                    verbose=False,
                    imgsz=cfg["image_size"],
                    conf=0.35,
                    iou=cfg["iou"],
                    save=False,
                )[0]
                counts[key].update(model.names[int(cls)] for cls in result.boxes.cls.tolist())
    return {"condition": condition, "samples": samples, **counts}
