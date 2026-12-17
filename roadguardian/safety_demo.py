"""Disposable metric classroom scene. Every vehicle and measurement is authored."""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
import uvicorn

from . import monitor, review, safety_api, web

SETTINGS = {
    "location": "Practice junction",
    "corners": [[x / 960, y / 540] for x, y in [(80, 30), (880, 30), (880, 510), (80, 510)]],
    "centre": [0.5, 0.5],
    "width_m": 40,
    "depth_m": 24,
    "verified": True,
    "ambulance": "manual",
    "track_id": 7,
    "direction": "down",
}


def frame(i):
    t = i / 10
    # Scripted crossing, two approaching vehicles braking, delayed ambulance and lead car.
    paths = [
        (1, "car", 6 + 5 * t, 12),
        (2, "motorcycle", 20, 12 + 4 * (t - 3.9)),
        (3, "car", 5 + 3 * min(t, 2.6), 20),
        (4, "car", 25 - 3 * min(t, 2.6), 20),
        (7, "truck", 36, 8 + 4 * min(t, 1)),
        (8, "car", 36, 18),
    ]
    tracks = []
    for tid, label, x, y in paths:
        if y < 2 or y > 23:
            continue
        x, y = 80 + 20 * x, 30 + 20 * y
        width = 12 if tid == 2 else 22
        tracks.append(
            {"id": tid, "label": label, "confidence": 1.0, "box": [x - width, y - 34, x + width, y]}
        )
    return {"time": t, "tracks": tracks}


def fixture():
    return {
        "synthetic": True,
        "clipId": "synthetic-safety",
        "name": "synthetic-safety.mp4",
        "width": 960,
        "height": 540,
        "fps": 10,
        "processingFps": None,
        "device": "synthetic",
        "frames": [frame(i) for i in range(60)],
        "practiceCalibration": SETTINGS,
    }


def draw(row):
    image = np.full((540, 960, 3), (52, 54, 42), np.uint8)
    for x in [480, 800]:
        cv2.rectangle(image, (x - 62, 0), (x + 62, 540), (80, 71, 62), -1)
    for y in [254, 414]:
        cv2.rectangle(image, (0, y - 52), (960, y + 52), (80, 71, 62), -1)
        for x in range(0, 960, 48):
            cv2.line(image, (x, y + 22), (x + 24, y + 22), (156, 149, 135), 2)
    for x, y in [(80, 30), (880, 30), (880, 510), (80, 510), (480, 270)]:
        cv2.circle(image, (x, y), 6, (160, 255, 65), -1)
    cv2.putText(
        image,
        "SYNTHETIC  /  SAFETY LAB",
        (116, 67),
        cv2.FONT_HERSHEY_DUPLEX,
        0.62,
        (241, 240, 233),
        1,
        cv2.LINE_AA,
    )
    for track in row["tracks"]:
        x, y, r, b = map(round, track["box"])
        ambulance = track["id"] == 7
        colour = (
            (239, 242, 247) if ambulance else (198, 138, 65) if track["id"] % 2 else (40, 153, 220)
        )
        cv2.rectangle(image, (x, y), (r, b), colour, -1)
        cv2.rectangle(image, (x + 4, y + 4), (r - 4, y + 11), (78, 62, 45), -1)
        if ambulance:
            cv2.putText(
                image, "EMS", (x + 4, b - 5), cv2.FONT_HERSHEY_DUPLEX, 0.51, (30, 40, 190), 1
            )
    return image


def main():
    if not (web.DIST / "index.html").is_file():
        raise SystemExit("Build the dashboard with npm run build --prefix frontend first.")
    Path("work").mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="safety-lab-", dir="work") as tmp:
        folder = Path(tmp)
        web.FOOTAGE = monitor.RESULTS = folder
        web.app.state.practice = True
        safety_api.HISTORY = folder / "safety.sqlite3"
        factory = review.database(folder / "practice.sqlite3")

        def practice_session():
            with factory() as db:
                yield db

        web.app.dependency_overrides[review.session] = practice_session
        log = fixture()
        path = folder / log["name"]
        command = [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-s",
            "960x540",
            "-r",
            "10",
            "-pix_fmt",
            "bgr24",
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as pipe:
            for row in log["frames"]:
                pipe.stdin.write(draw(row).tobytes())
        if pipe.returncode:
            raise RuntimeError("FFmpeg failed to encode the safety exercise.")
        monitor.result_path(path).write_text(json.dumps(log))
        try:
            uvicorn.run(web.app, host="127.0.0.1", port=3002, proxy_headers=False)
        finally:
            factory.kw["bind"].dispose()


if __name__ == "__main__":
    main()
