import csv
import subprocess
import sys
import tomllib
import unittest
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import cv2
import numpy as np

from roadguardian.core import CSV_FIELDS, VideoClock
from roadguardian.display import Display
from roadguardian.vision import VehicleTracker, Video

ROOT = Path(__file__).resolve().parents[1]


class PhaseOneTests(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "roadguardian", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False, timeout=30,
        )

    def test_missing_and_corrupt_input(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            broken = path / "broken.mp4"
            broken.write_bytes(b"This is not a video")
            for video, expected in ((path / "missing.mp4", "does not exist"),
                                    (broken, "Cannot open video")):
                with self.subTest(video=video.name):
                    output = path / "result.csv"
                    result = self.cli("--video", video, "--headless", "--csv", output)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertIn(expected, result.stderr)
                    self.assertFalse(output.exists())

    def test_clock_advances_with_missing_repeated_and_backward_times(self):
        clock = VideoClock(10)
        self.assertEqual(
            [round(clock.read(ms), 3) for ms in (0, float("nan"), 100, 20, 475)],
            [0, 0.1, 0.2, 0.3, 0.475],
        )

    def test_readable_video_timestamps_and_visibility_mode(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.avi"
            writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 12, (96, 64))
            self.assertTrue(writer.isOpened())
            try:
                for shade in (12, 22, 32, 42):
                    writer.write(np.full((64, 96, 3), shade, dtype=np.uint8))
            finally:
                writer.release()

            video = Video(path)
            try:
                timestamps = [time for time, image in video.frames()]
                self.assertEqual((video.width, video.height, video.fps), (96, 64, 12))
                self.assertEqual(len(timestamps), 4)
                self.assertTrue(all(a < b for a, b in pairwise(timestamps)))
            finally:
                video.close()
            result = self.cli("--video", path, "--inspect", "--headless",
                              "--weights", path.with_suffix(".pt"))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("VISIBILITY REVIEW", result.stdout)
            self.assertIn("Processed 4 frames", result.stdout)

    def test_bytetrack_preserves_ids_within_a_clip_and_resets_in_a_new_clip(self):
        settings = tomllib.loads((ROOT / "config.toml").read_text())["tracker"]
        names = {2: "car", 3: "motorcycle"}
        first = VehicleTracker(settings, names, 30)
        from ultralytics.engine.results import Boxes

        def detections(offset):
            return Boxes(np.array([
                [-5 + offset, 50, 80 + offset, 80, 0.95, 2],
                [135 + offset, 51, 175 + offset, 79, 0.87, 3],
            ], dtype=np.float32), orig_shape=(200, 200))

        first_frame = first.update(detections(0))
        self.assertEqual([track.track_id for track in first_frame], [1, 2])
        self.assertEqual(first_frame[0].box, (0, 50, 80, 80))
        self.assertEqual([track.track_id for track in first.update(detections(3))], [1, 2])
        empty = Boxes(np.empty((0, 6), dtype=np.float32), orig_shape=(200, 200))
        self.assertEqual(first.update(empty), ())
        self.assertEqual(first.tracker.frame_id, 3)
        second = VehicleTracker(settings, names, 30)
        self.assertEqual([track.track_id for track in second.update(detections(0))], [1, 2])
        self.assertEqual(second.tracker.frame_id, 1)

    def test_fixture_csv_schema_and_times(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "tracks.csv"
            result = self.cli("--fixture", "--headless", "--csv", path)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("SYNTHETIC FIXTURE", result.stdout)
            with path.open(newline="", encoding="utf-8") as csv_file:
                reader = csv.DictReader(csv_file)
                self.assertEqual(tuple(reader.fieldnames), CSV_FIELDS)
                rows = list(reader)
            self.assertEqual(len(rows), 96)
            self.assertEqual((int(rows[0]["frame"]), int(rows[-1]["frame"])), (0, 47))
            self.assertEqual({row["clip_id"] for row in rows}, {"synthetic-fixture"})
            for track_id, label in (("1", "motorcycle"), ("2", "car")):
                track = [row for row in rows if row["track_id"] == track_id]
                self.assertEqual({row["class"] for row in track}, {label})
                times = [float(row["timestamp_s"]) for row in track]
                self.assertEqual(len(times), 48)
                self.assertTrue(all(a < b for a, b in pairwise(times)))
                for row in track:
                    x1, y1, x2, y2 = (float(row[field]) for field in ("x1", "y1", "x2", "y2"))
                    self.assertTrue(0 <= x1 < x2 <= 640 and 0 <= y1 < y2 <= 360)
                    self.assertTrue(0 <= float(row["confidence"]) <= 1)

    def test_keyboard_pause_step_resume_and_quit(self):
        with (
            patch.dict("os.environ", {"DISPLAY": ":test"}),
            patch("roadguardian.display.cv2.namedWindow"),
            patch("roadguardian.display.cv2.resizeWindow"),
            patch("roadguardian.display.cv2.getWindowProperty", return_value=1),
            patch("roadguardian.display.cv2.imshow"),
            patch("roadguardian.display.cv2.waitKey", side_effect=map(ord, " n q")),
        ):
            display = Display("TEST", 640, 360, 12)
            self.assertTrue(display.show(None, (), 0, 100, 0.01))
            self.assertTrue(display.paused)
            self.assertTrue(display.show(None, (), 0.083, 100, 0.01))
            self.assertFalse(display.paused)
            self.assertFalse(display.show(None, (), 0.167, 100, 0.01))


if __name__ == "__main__":
    unittest.main()
