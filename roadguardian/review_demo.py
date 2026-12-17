"""A disposable classroom exercise with an authored track and generated pixels."""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
import uvicorn

from . import monitor, review, safety_api, web


def generate(folder):
    path = folder / "synthetic-crossing.mp4"
    frames = []
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-s",
        "640x360",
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
    with subprocess.Popen(command, stdin=subprocess.PIPE) as ffmpeg:
        for i in range(35):
            y = 110 + i * 6
            image = np.full((360, 640, 3), (59, 51, 43), np.uint8)
            cv2.rectangle(image, (160, 0), (480, 360), (80, 75, 68), -1)
            cv2.line(image, (160, 180), (480, 180), (255, 255, 255), 4)
            cv2.rectangle(image, (33, 10), (97, 76), (20, 20, 20), -1)
            cv2.circle(image, (65, 42), 21, (0, 0, 255), -1)
            cv2.putText(
                image,
                "SYNTHETIC TEST",
                (365, 36),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (255, 255, 255),
                2,
            )
            cv2.rectangle(image, (254, y - 76), (386, y), (176, 96, 21), -1)
            cv2.rectangle(image, (269, y - 33), (371, y - 11), (250, 250, 250), -1)
            cv2.putText(
                image, "XX00ZZ0000", (273, y - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (10, 10, 10), 1
            )
            ffmpeg.stdin.write(image.tobytes())
            track = {"id": 9, "label": "car", "confidence": 1.0, "box": [254, y - 76, 386, y]}
            frames.append({"time": i / 10, "tracks": [track]})
    if ffmpeg.returncode:
        raise RuntimeError("FFmpeg could not encode the exercise.")
    result = {
        "synthetic": True,
        "clipId": path.stem,
        "name": path.name,
        "width": 640,
        "height": 360,
        "fps": 10,
        "processingFps": None,
        "frames": frames,
        "device": "synthetic",
    }
    monitor.result_path(path).write_text(json.dumps(result))
    return path


def main():
    if not (web.DIST / "index.html").is_file():
        raise SystemExit("Build the dashboard with npm run build --prefix frontend first.")
    Path("work").mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="exercise-", dir="work") as temporary:
        folder = Path(temporary)
        web.FOOTAGE = monitor.RESULTS = folder
        web.app.state.practice = True
        safety_api.HISTORY = folder / "safety.sqlite3"
        generate(folder)
        factory = review.database(folder / "practice.sqlite3")

        def practice_session():
            with factory() as db:
                yield db

        web.app.dependency_overrides[review.session] = practice_session
        print("Synthetic exercise only. All practice records reset when the server exits.")
        try:
            uvicorn.run(web.app, host="127.0.0.1", port=3001, proxy_headers=False)
        finally:
            factory.kw["bind"].dispose()


if __name__ == "__main__":
    main()
