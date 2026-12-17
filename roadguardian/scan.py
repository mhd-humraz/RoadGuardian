"""Run candidate rules on a completed tracking log without retaining source frames."""

from collections import Counter
from contextlib import closing
from typing import Literal

import cv2
from pydantic import BaseModel, Field, model_validator

from . import recognition
from .rules import Candidate, HelmetVotes, RedCrossings, SignalRule, masked_preview
from .vision import Video


class ScanOptions(BaseModel):
    helmet: bool = False
    signal: SignalRule | None = None

    @model_validator(mode="after")
    def selected(self):
        if not self.helmet and self.signal is None:
            raise ValueError("Choose at least one check.")
        return self


class Flag(BaseModel):
    track_id: int = Field(gt=0)
    frame: int = Field(ge=0)
    kind: Literal["helmet", "red_light"]


def vehicle(frame, tid):
    for row in frame["tracks"]:
        if row["id"] == tid:
            return row
    raise ValueError("That vehicle has no track on this frame.")


def manual(path, frames, flag):
    if flag.frame >= len(frames):
        raise ValueError("Choose a frame within the clip.")
    track = vehicle(frames[flag.frame], flag.track_id)
    if flag.kind == "helmet" and track["label"] != "motorcycle":
        raise ValueError("Select a motorcycle for a helmet check.")
    candidate = Candidate(flag.kind, flag.track_id, flag.frame, "Flagged manually by the operator.")
    with closing(Video(path)) as video:
        ok = video.capture.set(cv2.CAP_PROP_POS_FRAMES, flag.frame)
        ok, image = video.capture.read() if ok else (False, None)
    return candidate, masked_preview(image, track["box"]) if ok else None


def scan(path, log, options):
    frames = log["frames"]
    interval = max(1, round(log["fps"] / 6))
    helmets = HelmetVotes()
    signals = RedCrossings(options.signal) if options.signal else None
    counts = Counter(helmet=0, no_helmet=0, uncertain=0, red_frames=0)
    results = []
    with closing(Video(path)) as video:
        for i, frame in enumerate(frames):
            if i == 0:
                image = video.first
            else:
                ok, image = video.capture.read()
                if not ok:
                    raise ValueError(
                        "Video ended early. Check the recording and run tracking again."
                    )
            events = signals.update(i, frame, image) if signals else []
            if signals and signals.red_frames:
                counts["red_frames"] += 1
            if options.helmet and i % interval == 0:
                bikes = [t for t in frame["tracks"] if t["label"] == "motorcycle"]
                matches = recognition.riders(image, bikes) if bikes else {}
                for bike in bikes:
                    tid = bike["id"]
                    label, score = recognition.classify(image, bike["box"], matches.get(tid))
                    counts[label] += 1
                    event = helmets.observe(tid, i, frame["time"], label, score)
                    if event:
                        events.append(event)
            for event in events:
                box = vehicle(frame, event.track_id)["box"]
                line = options.signal.line if event.kind == "red_light" else None
                results.append((event, masked_preview(image, box, line)))
    return results, dict(counts)
