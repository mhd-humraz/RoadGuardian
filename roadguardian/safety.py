"""Experimental ground-plane conflict screens for a single fixed camera."""

import math
import subprocess
from collections import defaultdict, deque
from dataclasses import dataclass
from itertools import combinations
from typing import Literal

import cv2
import numpy as np
from pydantic import BaseModel, Field

from .rules import DIRECTIONS, Point


class Settings(BaseModel):
    location: str = Field(min_length=1, max_length=48, pattern=r"^[A-Za-z0-9][A-Za-z0-9 _.-]*$")
    corners: tuple[Point, Point, Point, Point]
    centre: Point
    width_m: float = Field(ge=3, le=150)
    depth_m: float = Field(ge=3, le=150)
    verified: bool = Field(strict=True)
    ttc_s: float = Field(default=1.5, ge=0.2, le=5)
    clearance_m: float = Field(default=2, ge=0.5, le=5)
    pet_s: float = Field(default=1.5, ge=0.1, le=5)
    zone_m: float = Field(default=1, ge=0.25, le=4)
    delay_s: float = Field(default=3, ge=1, le=60)
    direction: Literal["up", "down", "left", "right"] = "down"
    ambulance: Literal["off", "manual", "model"] = "off"
    track_id: int | None = Field(default=None, gt=0)


def check_clock(path, log):
    """Compare recorded times with source presentation timestamps, including fallback logs."""
    try:
        probe = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "frame=best_effort_timestamp_time",
                "-of",
                "csv=p=0",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=45,
            check=True,
        )
        pts = np.array(
            [float(line.split(",")[0]) for line in probe.stdout.splitlines() if line.strip()]
        )
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise ValueError(
            "Cannot verify source timing. Install FFprobe and check the recording."
        ) from exc
    times = np.array([f["time"] for f in log["frames"]])
    if (
        len(pts) != len(times)
        or len(times) < 6
        or not np.isfinite(pts).all()
        or not np.isfinite(times).all()
        or np.any(np.diff(times) <= 0)
        or np.any(np.diff(pts) <= 0)
        or np.max(np.diff(pts)) > 0.200001
        or not np.allclose(pts - pts[0], times - times[0], atol=0.004, rtol=0)
    ):
        raise ValueError(
            "Timing is incomplete, too sparse or inconsistent. Safety estimates withheld."
        )


class Plane:
    """Map a measured rectangle to metres. Reject extrapolation outside its boundary."""

    def __init__(self, cfg):
        if not cfg.verified:
            raise ValueError("Confirm the survey and source timing before estimating risk.")
        self.image = np.float32(cfg.corners)
        w, h = cfg.width_m, cfg.depth_m
        if (
            not cv2.isContourConvex(self.image)
            or cv2.contourArea(self.image, oriented=True) < 0.04
            or min(math.dist(a, b) for a, b in zip(self.image, np.roll(self.image, 1, axis=0)))
            < 0.055
        ):
            raise ValueError("Mark a larger convex rectangle, clockwise from the top left.")
        if 2 * cfg.zone_m >= min(w, h):
            raise ValueError("The conflict zone must fit inside the measured road area.")
        corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        self.matrix = cv2.getPerspectiveTransform(self.image, corners)
        self.inverse = cv2.getPerspectiveTransform(corners, self.image)
        self.centre = (w / 2, h / 2)
        check = self.project(cfg.centre)
        if check is None or math.dist(check, self.centre) > min(0.5, 0.04 * min(w, h)):
            raise ValueError("The independent centre marker does not match the measured rectangle.")

    @staticmethod
    def transform(m, p):
        x, y = p
        z = m[2, 0] * x + m[2, 1] * y + m[2, 2]
        return tuple(float((m[k, 0] * x + m[k, 1] * y + m[k, 2]) / z) for k in (0, 1))

    def project(self, p):
        if cv2.pointPolygonTest(self.image, p, False) < 0:
            return None
        return self.transform(self.matrix, p)

    def pixel(self, p):
        return self.transform(self.inverse, p)


@dataclass(frozen=True)
class Sample:
    frame: int
    time: float
    xy: tuple[float, float]


def velocity(window):
    first, last = window[0], window[-1]
    dt = last.time - first.time
    if len(window) < 3 or dt < 0.25:
        return None
    return ((last.xy[0] - first.xy[0]) / dt, (last.xy[1] - first.xy[1]) / dt)


def time_to_contact(p, v, q, u, radius):
    """First future contact between two constant-velocity points with combined radius."""
    x, y = q[0] - p[0], q[1] - p[1]
    dx, dy = u[0] - v[0], u[1] - v[1]
    a = dx * dx + dy * dy
    b = x * dx + y * dy
    c = x * x + y * y - radius * radius
    discriminant = b * b - a * c
    if c <= 0 or b >= 0 or a < 0.25 or discriminant < 0:
        return None
    return (-b - math.sqrt(discriminant)) / a


def boundary_time(a, b, centre, radius):
    """Interpolate one entry or exit between two samples on opposite sides."""
    left, right = 0.0, 1.0
    outside = math.dist(a.xy, centre) > radius
    for _ in range(20):
        mid = (left + right) / 2
        p = tuple(x + mid * (y - x) for x, y in zip(a.xy, b.xy))
        if (math.dist(p, centre) > radius) == outside:
            left = mid
        else:
            right = mid
    return a.time + right * (b.time - a.time)


def analyze(log, cfg, ambulances):
    plane = Plane(cfg)
    windows = defaultdict(deque)
    entries, waiting, events = {}, {}, {}
    occupied = []
    visits = []
    seen = set()
    qualified = set()
    dx, dy = DIRECTIONS[cfg.direction]

    def emit(kind, ids, sample, value, where):
        key = (kind, *sorted(ids))
        if key not in events:
            events[key] = {
                "kind": kind,
                "tracks": ids,
                "frame": sample.frame,
                "time": sample.time,
                "seconds": round(value, 3),
                "point": plane.pixel(where),
            }

    for index, frame in enumerate(log["frames"]):
        now = frame["time"]
        motions = {}
        zone_ids = set()
        for track in frame["tracks"]:
            tid = track["id"]
            x1, _, x2, y2 = track["box"]
            point = plane.project(((x1 + x2) / (2 * log["width"]), y2 / log["height"]))
            if point is None:
                continue
            sample = Sample(index, now, point)
            seen.add(tid)
            if math.dist(point, plane.centre) <= cfg.zone_m:
                zone_ids.add(tid)
            history = windows[tid]
            if history and (
                history[-1].frame != index - 1
                or math.dist(history[-1].xy, point) > 45 * (now - history[-1].time)
            ):
                history.clear()
                entries.pop(tid, None)
            if history:
                prev = history[-1]
                inside = math.dist(point, plane.centre) <= cfg.zone_m
                if inside != (math.dist(prev.xy, plane.centre) <= cfg.zone_m):
                    crossing = boundary_time(prev, sample, plane.centre, cfg.zone_m)
                    if inside:
                        entries[tid] = (crossing, sample)
                    elif tid in entries:
                        entered, first = entries.pop(tid)
                        if sample.frame - first.frame >= 2:
                            visits.append((entered, crossing, tid, first, index))
            history.append(sample)
            while len(history) > 1 and now - history[1].time >= 0.4:
                history.popleft()
            speed = velocity(history)
            if speed is not None:
                motions[tid] = (sample, speed)
                qualified.add(tid)

        occupied.append(zone_ids)
        for a, b in combinations(motions, 2):
            p, v = motions[a]
            q, u = motions[b]
            ttc = time_to_contact(p.xy, v, q.xy, u, cfg.clearance_m)
            if (
                ttc is not None
                and ttc <= cfg.ttc_s
                and all(
                    0 <= position.xy[0] + speed[0] * ttc <= cfg.width_m
                    and 0 <= position.xy[1] + speed[1] * ttc <= cfg.depth_m
                    for position, speed in ((p, v), (q, u))
                )
            ):
                emit("ttc", [a, b], p, ttc, tuple((x + y) / 2 for x, y in zip(p.xy, q.xy)))

        # A persistent slow vehicle ahead is only a cue for an operator to inspect.
        active = {}
        for a in ambulances.keys() & motions.keys():
            p, v = motions[a]
            if index < ambulances[a] or math.hypot(*v) > 1:
                continue
            for b, (q, u) in motions.items():
                if a == b or math.hypot(*u) > 1:
                    continue
                x, y = q.xy[0] - p.xy[0], q.xy[1] - p.xy[1]
                if 2 <= x * dx + y * dy <= 12 and abs(x * dy - y * dx) <= 1.8:
                    start = active[a, b] = waiting.get((a, b), now)
                    if now - start >= cfg.delay_s:
                        emit("delay", [a, b], p, now - start, p.xy)
        waiting = active

    # PET uses observed empty time between two complete zone visits. Overlap has no positive PET.
    last_exit = None
    for entered, exited, tid, sample, exit_frame in sorted(visits, key=lambda visit: visit[0]):
        if last_exit:
            end, other, last_frame = last_exit
            gap = entered - end
            if (
                other != tid
                and 0 < gap <= cfg.pet_s
                and not any(occupied[last_frame : sample.frame])
            ):
                emit("pet", [other, tid], sample, gap, plane.centre)
        if not last_exit or exited > last_exit[0]:
            last_exit = exited, tid, exit_frame

    ring = [
        plane.pixel(
            (plane.centre[0] + cfg.zone_m * math.cos(t), plane.centre[1] + cfg.zone_m * math.sin(t))
        )
        for t in np.linspace(0, 2 * math.pi, 65)
    ]
    return {
        "events": sorted(events.values(), key=lambda e: e["frame"]),
        "covered": len(seen),
        "qualified": len(qualified),
        "visits": len(visits),
        "zone": ring,
        "ambulances": sorted(ambulances),
    }
