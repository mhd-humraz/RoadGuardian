"""OpenCV preview and keyboard controls."""

import os
import sys
from collections import Counter

import cv2
import numpy as np

from .core import CLASSES

COLORS = {
    "motorcycle": (90, 218, 255),
    "car": (100, 235, 125),
    "bus": (255, 190, 100),
    "truck": (165, 155, 255),
}
FONT = cv2.FONT_HERSHEY_SIMPLEX


class Display:
    def __init__(self, label, width, height, fps):
        if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
            raise RuntimeError("No X11 display available. Use --headless or run from a Linux desktop.")
        self.name = f"RoadGuardian AI | {label}"
        self.label = label
        self.width, self.height, self.fps = width, height, fps
        self.paused = False
        cv2.namedWindow(self.name, cv2.WINDOW_NORMAL)
        scale = min(1.0, 1200 / max(width, 620), 820 / (height + 64))
        cv2.resizeWindow(self.name, round(max(width, 620) * scale), round((height + 64) * scale))

    def show(self, image, tracks, timestamp, processing_fps, elapsed):
        if image is None:
            image = np.full((self.height, self.width, 3), (41, 46, 48), dtype=np.uint8)
            cv2.line(image, (0, 190), (self.width - 1, 190), (116, 116, 116), 2)
        height, width = image.shape[:2]
        for track in tracks:
            color = COLORS[track.label]
            x1, y1, x2, y2 = (round(value) for value in track.box)
            cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
            text = f"#{track.track_id} {track.label} {track.confidence:.2f}"
            cv2.putText(image, text, (max(0, x1), max(16, y1 - 4)), FONT, 0.52, color, 2)

        canvas = cv2.copyMakeBorder(
            image, 64, 0, 0, max(0, 620 - width), cv2.BORDER_CONSTANT, value=(23, 25, 27)
        )
        cv2.putText(
            canvas, f"{width}x{height}   Source {self.fps:.2f} FPS   Processing {processing_fps:.2f} FPS",
            (10, 44), FONT, 0.49, (221, 224, 226), 1, cv2.LINE_AA,
        )
        if self.label != "VISIBILITY REVIEW":
            counts = Counter(track.label for track in tracks)
            summary = "    ".join(f"{name} {counts[name]}" for name in CLASSES)
            cv2.putText(
                canvas, f"In frame {len(tracks)}    {summary}", (10, 60),
                FONT, 0.46, (138, 230, 208), 1, cv2.LINE_AA,
            )
        delay = max(1, round((1 / self.fps - elapsed) * 1000))
        while True:
            status = "PAUSED" if self.paused else "PLAYING"
            cv2.rectangle(canvas, (0, 0), (canvas.shape[1] - 1, 25), (23, 25, 27), -1)
            cv2.putText(
                canvas, f"{self.label}   {timestamp:.3f}s   {status}",
                (10, 20), FONT, 0.57, (240, 240, 240), 1, cv2.LINE_AA,
            )
            cv2.imshow(self.name, canvas)
            key = cv2.waitKey(50 if self.paused else delay) & 0xFF
            if key in (ord("q"), ord("Q"), 27) or not self.is_open():
                return False
            if key == ord(" "):
                self.paused = not self.paused
            elif self.paused and key in (ord("n"), ord("N")):
                return True
            if not self.paused:
                return True

    def is_open(self):
        try:
            return cv2.getWindowProperty(self.name, cv2.WND_PROP_VISIBLE) >= 1
        except cv2.error:
            return False

    def close(self):
        cv2.destroyAllWindows()
