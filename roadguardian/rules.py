"""Candidate rules use normalized camera geometry and the original frame clock."""

import math
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Annotated, Literal

import cv2
from pydantic import BaseModel, Field, model_validator

Fraction = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Point = tuple[Fraction, Fraction]
DIRECTIONS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


class SignalRule(BaseModel):
    signal: tuple[Point, Point]
    line: tuple[Point, Point]
    direction: Literal["up", "down", "left", "right"]

    @model_validator(mode="after")
    def check_geometry(self):
        (x, y), (x2, y2) = self.signal
        if min(abs(x2 - x), abs(y2 - y)) < 0.002:
            raise ValueError("Select two opposite corners of the signal.")
        a, b = self.line
        if (
            math.dist(a, b) < 0.04
            or abs(side(a, b, DIRECTIONS[self.direction], vector=True)) < 0.02
        ):
            raise ValueError("Draw a longer line across the chosen direction of travel.")
        return self


@dataclass
class Candidate:
    kind: str
    track_id: int
    frame: int
    reason: str
    score: float | None = None


def light_state(image, signal):
    h, w = image.shape[:2]
    (x, y), (x2, y2) = signal
    left, right = sorted([round(x * w), round(x2 * w)])
    top, bottom = sorted([round(y * h), round(y2 * h)])
    if min(right - left, bottom - top) < 4:
        return "unknown"
    hue, sat, value = cv2.split(cv2.cvtColor(image[top:bottom, left:right], cv2.COLOR_BGR2HSV))
    vivid = (sat >= 110) & (value >= 145)
    masks = {
        "red": (hue <= 9) | (hue >= 170),
        "amber": (hue >= 13) & (hue <= 34),
        "green": (hue >= 40) & (hue <= 95),
    }
    scores = sorted(
        ((int((vivid & mask).sum()), color) for color, mask in masks.items()), reverse=True
    )
    count, color = scores[0]
    if count < max(8, hue.size * 0.035) or count <= 2 * scores[1][0]:
        return "unknown"
    return color


def side(a, b, point, vector=False):
    x, y = point
    if not vector:
        x -= a[0]
        y -= a[1]
    return (b[0] - a[0]) * y - (b[1] - a[1]) * x


class RedCrossings:
    """Require a stable red lamp and a crossing of the finite stop segment."""

    def __init__(self, rule):
        self.rule = rule
        self.red_frames = 0
        self.before = {}
        self.reported = set()

    def update(self, index, frame, image):
        state = light_state(image, self.rule.signal)
        self.red_frames = self.red_frames + 1 if state == "red" else 0
        if not self.red_frames:
            self.before.clear()
            return []
        height, width = image.shape[:2]
        a, b = self.rule.line
        normal = math.copysign(1, side(a, b, DIRECTIONS[self.rule.direction], vector=True))
        results = []
        for track in frame["tracks"]:
            tid = track["id"]
            if tid in self.reported:
                continue
            x1, _, x2, y2 = track["box"]
            point = ((x1 + x2) / (2 * width), y2 / height)
            distance = normal * side(a, b, point) / math.dist(a, b)
            if distance < -0.004:
                self.before[tid] = (point, frame["time"], index)
            elif distance > 0.004 and tid in self.before:
                previous, time, start = self.before.pop(tid)
                if self.red_frames < 3 or index - start > 8 or not 0 < frame["time"] - time <= 0.5:
                    continue
                dx, dy = DIRECTIONS[self.rule.direction]
                if dx * (point[0] - previous[0]) + dy * (point[1] - previous[1]) <= 0:
                    continue
                if side(previous, point, a) * side(previous, point, b) <= 0:
                    self.reported.add(tid)
                    results.append(
                        Candidate(
                            "red_light",
                            tid,
                            index,
                            f"Bottom centre crossed {self.rule.direction} after {self.red_frames} red frames.",
                        )
                    )
        return results


class HelmetVotes:
    """Each vote belongs to a rider associated with a tracked motorcycle."""

    def __init__(self):
        self.windows = defaultdict(lambda: deque(maxlen=3))
        self.reported = set()

    def observe(self, tid, index, time, label, score):
        window = self.windows[tid]
        window.append((time, label, score))
        if tid in self.reported or len(window) < 3 or time - window[0][0] > 1.5:
            return None
        if all(vote == "no_helmet" for _, vote, _ in window):
            self.reported.add(tid)
            return Candidate(
                "helmet",
                tid,
                index,
                "Three consecutive no-helmet observations.",
                min(conf for _, _, conf in window),
            )
        return None


def masked_preview(image, box, line=None):
    """Retain only coarse colour context. No source pixels or crops are written."""
    try:
        if image is None or min(image.shape[:2]) < 48:
            return None
        h, w = image.shape[:2]
        # Blur the full scene, including pedestrians and the subject plate.
        tiny = cv2.resize(image, (18, 12), interpolation=cv2.INTER_AREA)
        tiny = cv2.GaussianBlur(tiny, (5, 5), 1.35)
        width, height = 640, max(1, round(640 * h / w))
        preview = cv2.resize(tiny, (width, height), interpolation=cv2.INTER_LINEAR)
        x1, y1, x2, y2 = box
        cv2.rectangle(
            preview,
            (int(x1 * width / w), int(y1 * height / h)),
            (int(x2 * width / w), int(y2 * height / h)),
            (180, 240, 20),
            3,
        )
        if line:
            a, b = [(round(x * width), round(y * height)) for x, y in line]
            cv2.line(preview, a, b, (55, 55, 255), 3)
        ok, encoded = cv2.imencode(".jpg", preview)
        return encoded.tobytes() if ok else None
    except (cv2.error, ValueError, TypeError, OverflowError):
        return None
