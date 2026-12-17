"""One local analysis at a time. ByteTrack's ID counter is process-wide."""

import csv
import json
import tomllib
from contextlib import closing
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Condition, Thread

import cv2

from .core import CSV_FIELDS, Track
from .tracking import CONFIG, load_model, measure_frames
from .vision import Video

MAX_FRAMES = 3600
RESULTS = Path("evidence/monitor")
ACTIVE = {"processing", "paused", "stopping"}


def result_path(path):
    """Invalidate cached metadata if the video, model or settings change."""
    config = CONFIG.read_bytes()
    weights = Path(tomllib.loads(config.decode())["detector"]["weights"])
    key = sha256(config)
    for file in (path, weights):
        stat = file.stat() if file.exists() else None
        key.update(
            str((file, stat.st_size if stat else 0, stat.st_mtime_ns if stat else 0)).encode()
        )
    return RESULTS / (key.hexdigest() + ".json")


def track_csv(result):
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(CSV_FIELDS)
    for index, frame in enumerate(result["frames"]):
        for row in frame["tracks"]:
            track = Track(row["id"], row["label"], row["confidence"], row["box"])
            writer.writerow(track.csv_row(result["clipId"], index, frame["time"]))
    return output.getvalue()


def serialize(track):
    return {
        "id": track.track_id,
        "label": track.label,
        "confidence": round(track.confidence, 4),
        "box": [round(value, 2) for value in track.box],
    }


class Monitor:
    def __init__(self):
        self.condition = Condition()
        self.state = {"status": "idle"}

    def snapshot(self):
        with self.condition:
            return self.state.copy()

    def start(self, path):
        with self.condition:
            if self.state["status"] in ACTIVE:
                raise ValueError("Another video is being processed. Finish or stop it first.")
            self.state = {"status": "processing", "name": path.name, "count": 0, "total": 0}
            Thread(target=self._process, args=(path,), daemon=True).start()

    def control(self, name, action):
        with self.condition:
            status = self.state["status"]
            if status not in ("processing", "paused") or name != self.state["name"]:
                raise ValueError("This analysis is no longer active.")
            self.state["status"] = {"pause": "paused", "resume": "processing", "stop": "stopping"}[
                action
            ]
            self.condition.notify_all()

    def _proceed(self):
        """Called with the condition held at a safe point between frames or before publish."""
        self.condition.wait_for(lambda: self.state["status"] != "paused")
        if self.state["status"] == "stopping":
            self.state.update(status="stopped")
            return False
        return True

    def _collect(self, path, video):
        total = int(video.capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if total > MAX_FRAMES:
            raise ValueError(f"Choose a shorter clip (up to {MAX_FRAMES} frames), or use the CLI.")
        with self.condition:
            self.state.update(total=max(0, total))
        model = load_model(video.fps)
        frames = []
        for frame in measure_frames(video.frames(), lambda _, image: model.update(image)):
            if frame.index >= MAX_FRAMES:
                raise ValueError("Clip exceeds the browser limit. Use the CLI for long videos.")
            frames.append(
                {
                    "time": round(frame.timestamp, 6),
                    "tracks": [serialize(t) for t in frame.tracks],
                }
            )
            with self.condition:
                self.state.update(count=len(frames), processingFps=frame.processing_fps)
                if not self._proceed():
                    return None
        if not frames or (total > 0 and len(frames) < total - 1):
            raise ValueError(
                "Video ended before its declared length. Check the source or transcode it."
            )
        return {
            "clipId": path.stem,
            "name": path.name,
            "width": video.width,
            "height": video.height,
            "fps": video.fps,
            "processingFps": frame.processing_fps,
            "device": model.device,
            "frames": frames,
        }

    def _process(self, path):
        try:
            destination = result_path(path)
            with closing(Video(path)) as video:
                result = self._collect(path, video)
            if result is None:
                return
            destination.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=destination.parent) as folder:
                temp = Path(folder) / "result.json"
                with temp.open("w", encoding="utf-8") as file:
                    json.dump(result, file, allow_nan=False, separators=(",", ":"))
                with self.condition:
                    if not self._proceed():
                        return
                    if destination != result_path(path):
                        raise ValueError("Video or configuration changed. Run tracking again.")
                    temp.replace(destination)
                    self.state.update(status="ready")
        except Exception as exc:  # noqa: BLE001 - this is the worker thread boundary
            # Surface worker failures to the polling client so it can retry.
            with self.condition:
                self.state.update(status="error", error=str(exc))
