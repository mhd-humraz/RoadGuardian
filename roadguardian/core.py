"""Data contracts that can also be exercised without vision dependencies."""

import math
from dataclasses import dataclass

CLASSES = ("motorcycle", "car", "bus", "truck")
CSV_FIELDS = (
    "clip_id", "frame", "timestamp_s", "track_id", "class", "confidence",
    "x1", "y1", "x2", "y2",
)


@dataclass(frozen=True)
class Track:
    track_id: int
    label: str
    confidence: float
    box: tuple[float, float, float, float]

    def csv_row(self, clip_id, frame, timestamp_s):
        return (
            clip_id, frame, f"{timestamp_s:.6f}", self.track_id, self.label,
            f"{self.confidence:.4f}", *(f"{value:.2f}" for value in self.box),
        )


class VideoClock:
    """Use advancing decoder times, with a source-FPS fallback."""

    def __init__(self, fps):
        self.interval = 1 / fps
        self.previous = None

    def read(self, position_ms):
        time_s = position_ms / 1000
        if not math.isfinite(time_s) or time_s < 0:
            time_s = 0
        if self.previous is not None and time_s <= self.previous:
            time_s = self.previous + self.interval
        self.previous = time_s
        return time_s
