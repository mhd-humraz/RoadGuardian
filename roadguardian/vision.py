"""OpenCV file decoding, YOLO detection and per-clip ByteTrack state."""

import math
import os
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

from .core import CLASSES, Track, VideoClock


def configure_ultralytics():
    work = Path("work").resolve()
    config_dir = work / "ultralytics"
    config_dir.mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(config_dir)
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    os.environ["MPLCONFIGDIR"] = str(work / "matplotlib")


class Video:
    def __init__(self, path):
        if not path.is_file():
            raise ValueError(f"Video file does not exist or is not a regular file: {path}")
        self.capture = cv2.VideoCapture(str(path))
        try:
            if not self.capture.isOpened():
                raise ValueError(f"Cannot open video: {path}. Check file permissions and codec.")
            ok, self.first = self.capture.read()
            if not ok:
                raise ValueError(f"Cannot decode the first frame: {path}. Try a valid MP4 with H.264.")
            self.height, self.width = self.first.shape[:2]
            self.fps = self.capture.get(cv2.CAP_PROP_FPS)
            if not math.isfinite(self.fps) or self.fps <= 0:
                raise ValueError(f"Video has no usable source FPS: {path}. Try a constant-FPS copy.")
            self.clock = VideoClock(self.fps)
        except Exception:
            self.close()
            raise

    def frames(self):
        image = self.first
        self.first = None
        while image is not None:
            timestamp = self.clock.read(self.capture.get(cv2.CAP_PROP_POS_MSEC))
            yield timestamp, image
            ok, image = self.capture.read()
            if not ok:
                break

    def close(self):
        self.capture.release()


class VehicleTracker:
    def __init__(self, config, names, fps):
        configure_ultralytics()
        from ultralytics.trackers.byte_tracker import BYTETracker

        self.names = names
        self.tracker = BYTETracker(SimpleNamespace(**config), frame_rate=round(fps) or 1)

    def update(self, detections):
        tracks = self.tracker.update(detections)
        if not len(tracks):
            return ()
        height, width = detections.orig_shape
        tracks[:, :4] = np.clip(tracks[:, :4], 0, (width, height, width, height))
        # Ultralytics ByteTrack rows end in the original detection index.
        return tuple(
            Track(int(track_id), self.names[int(cls)], float(score),
                  (float(x1), float(y1), float(x2), float(y2)))
            for x1, y1, x2, y2, track_id, score, cls, _ in tracks
            if x1 < x2 and y1 < y2
        )


class Model:
    def __init__(self, weights, device, detector, tracker, fps):
        if weights.suffix.lower() != ".pt" or not weights.is_file():
            raise ValueError(
                f"Local .pt weights required: {weights}. See the README or use --fixture."
            )
        configure_ultralytics()
        import torch
        from ultralytics import YOLO

        if device != "cpu" and (not torch.cuda.is_available()
                                or int(device.split(":")[1]) >= torch.cuda.device_count()):
            raise ValueError(f"CUDA device {device} unavailable. Use --device cpu or install CUDA PyTorch.")
        self.model = YOLO(str(weights), task="detect")
        self.names = self.model.names
        self.class_ids = [index for index, name in self.names.items() if name in CLASSES]
        if {self.names[index] for index in self.class_ids} != set(CLASSES):
            raise ValueError(f"Weights must have all four labels: {', '.join(CLASSES)}.")
        self.detector = detector
        self.device = device
        self.tracks = VehicleTracker(tracker, self.names, fps)

    def update(self, image):
        result = self.model.predict(
            image, device=self.device, classes=self.class_ids, imgsz=self.detector["image_size"],
            conf=self.detector["confidence"], iou=self.detector["iou"], verbose=False, save=False,
        )[0]
        # Empty detections still advance the tracker and age lost tracks.
        return self.tracks.update(result.boxes.cpu().numpy())
