"""Shared detector setup and frame timing for the native and browser demos."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from .core import Track

CONFIG = Path(__file__).resolve().parents[1] / "config.toml"


def load_model(fps, config_path=CONFIG, device=None, weights=None):
    from .vision import Model

    with config_path.open("rb") as config_file:
        config = tomllib.load(config_file)
    detector = config["detector"]
    device = device or detector["device"]
    if device != "cpu" and not re.fullmatch(r"cuda:[0-9]+", device):
        raise ValueError("Device must be cpu or cuda:N, such as cuda:0.")
    if detector["confidence"] > config["tracker"]["track_low_thresh"]:
        raise ValueError("detector.confidence must be at or below track_low_thresh.")
    weights = weights or Path(detector["weights"])
    print(f"Loading local weights on {device}: {weights}", flush=True)
    return Model(weights, device, detector, config["tracker"], fps)


@dataclass
class Frame:
    index: int
    timestamp: float
    image: object
    tracks: tuple[Track, ...]
    elapsed: float
    processing_fps: float


def measure_frames(frames, detect):
    """Exclude waits for the caller, e.g. while an operator has paused playback."""
    total = 0.0
    index = 0
    while True:
        start = perf_counter()
        frame = next(frames, None)
        if frame is None:
            return
        timestamp, image = frame
        tracks = detect(index, image)
        elapsed = perf_counter() - start
        total += elapsed
        yield Frame(index, timestamp, image, tracks, elapsed, (index + 1) / max(total, 1e-9))
        index += 1
