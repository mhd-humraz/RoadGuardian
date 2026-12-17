"""Local integration tests use generated pixels and authored detections only."""

import csv
import tempfile
import time
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

from roadguardian import web
from roadguardian.__main__ import output_log
from roadguardian.core import Track
from roadguardian.dataset import validate
from roadguardian.monitor import Monitor


def generate(path, shade=5, count=6):
    with_writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 12, (96, 64))
    try:
        if not with_writer.isOpened():
            raise RuntimeError("Test MP4 encoder unavailable")
        for i in range(count):
            with_writer.write(np.full((64, 96, 3), shade + i, dtype=np.uint8))
    finally:
        with_writer.release()


class DatasetTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.rows = []
        for n, split in enumerate(("train", "validation", "test")):
            path = Path(directory.name) / (split + ".mp4")
            generate(path, 30 * n)
            self.rows.append(
                {
                    "clip_id": str(n),
                    "recording_id": str(n),
                    "local_path": str(path),
                    "permission_status": "authorized",
                    "permission_reference_local": "generated",
                    "split": split,
                }
            )

    def test_disjoint_recordings(self):
        self.assertEqual(validate(self.rows), {"train": 1, "validation": 1, "test": 1})

    def test_related_clips_use_one_split(self):
        self.rows[1]["recording_id"] = "0"
        with self.assertRaisesRegex(ValueError, "recording appears"):
            validate(self.rows)

    def test_identical_file_reassigned_to_other_split(self):
        self.rows[2]["local_path"] = self.rows[0]["local_path"]
        with self.assertRaisesRegex(ValueError, "content appears"):
            validate(self.rows)

    def test_incomplete_or_pending_permission(self):
        with self.assertRaisesRegex(ValueError, "Missing split"):
            validate(self.rows[:2])
        self.rows[1]["permission_status"] = "pending"
        with self.assertRaisesRegex(ValueError, "permission"):
            validate(self.rows)


class DemoModel:
    device = "cpu"

    def __init__(self):
        self.i = 0

    def update(self, image):
        self.i += 1
        if self.i == 2:
            return ()
        return (Track(1, "bus", 0.9, (4, 2, 25, 24)),)


class WebTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        for name, attr in [
            ("roadguardian.web.FOOTAGE", self.root / "footage"),
            ("roadguardian.monitor.RESULTS", self.root / "results"),
            ("roadguardian.web.monitor", Monitor()),
            ("roadguardian.monitor.load_model", lambda fps: DemoModel()),
        ]:
            mocked = patch(name, attr)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.client = TestClient(web.app, base_url="http://localhost:3000")
        self.addCleanup(self.client.close)
        self.path = self.root / "test.mp4"
        generate(self.path)
        self.uri = "/api/clips/test.mp4/"

    def upload(self):
        return self.client.post("/api/import?name=test.mp4", content=self.path.read_bytes())

    def wait_for(self, status):
        until = time.monotonic() + 6
        while time.monotonic() < until:
            state = web.monitor.snapshot()
            if state["status"] == status:
                return state
            time.sleep(0.02)
        self.fail(state)

    def test_failed_export_preserves_previous_csv(self):
        target = self.root / "evidence.csv"
        target.write_text("previous run")
        with self.assertRaises(RuntimeError), output_log(target) as writer:
            writer.writerow(["incomplete"])
            raise RuntimeError("operation interrupted")
        self.assertEqual(target.read_text(), "previous run")

    def test_local_import_and_invalid_media(self):
        self.assertEqual(self.client.get("/api/clips").json(), [])
        for name, expected in [("bad.mp4", 422), ("../escape.mp4", 400), ("file.png", 400)]:
            reply = self.client.post("/api/import", params={"name": name}, content=b"invalid")
            self.assertEqual(reply.status_code, expected)
        self.assertEqual(self.client.get("/api/clips").json(), [])
        self.assertEqual(self.upload().status_code, 201)
        self.assertEqual(self.upload().status_code, 409)
        self.assertEqual(self.client.get(self.uri + "csv").status_code, 404)
        response = self.client.get(self.uri + "video", headers={"Range": "bytes=0-31"})
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.content, self.path.read_bytes()[:32])

    def test_local_access_and_symlinks(self):
        for headers in ({"Origin": "https://other.example"}, {"Host": "other.example"}):
            self.assertIn(self.client.get("/api/clips", headers=headers).status_code, [400, 403])
        web.FOOTAGE.mkdir()
        (web.FOOTAGE / "test.mp4").symlink_to(self.path)
        self.assertEqual(self.client.get(self.uri + "video").status_code, 404)

    def test_tracking_log_and_empty_frame(self):
        self.upload()
        self.client.post(self.uri + "start")
        self.wait_for("ready")
        data = self.client.get(self.uri + "result").json()
        self.assertEqual(len(data["frames"]), 6)
        self.assertEqual(data["frames"][1]["tracks"], [])
        rows = list(csv.DictReader(StringIO(self.client.get(self.uri + "csv").text)))
        self.assertEqual([r["frame"] for r in rows], ["0", "2", "3", "4", "5"])
        self.assertEqual({r["class"] for r in rows}, {"bus"})
        self.assertEqual({r["clip_id"] for r in rows}, {"test"})
        self.assertEqual(rows[1]["timestamp_s"], "0.166667")
        self.assertGreater(data["processingFps"], 0)
        self.assertEqual([p.suffix for p in (self.root / "results").iterdir()], [".json"])
        generate(web.FOOTAGE / "test.mp4", 80, 9)
        self.assertEqual(self.client.get(self.uri + "result").status_code, 404)

    def test_pause_resume_stop_and_concurrent_start(self):
        self.upload()

        class Slow(DemoModel):
            def update(self, image):
                time.sleep(0.06)
                return super().update(image)

        with patch("roadguardian.monitor.load_model", return_value=Slow()):
            self.client.post(self.uri + "start")
            self.assertEqual(self.client.post(self.uri + "pause").json()["status"], "paused")
            self.assertEqual(self.client.post(self.uri + "start").status_code, 409)
            time.sleep(0.15)
            self.assertEqual(web.monitor.snapshot()["status"], "paused")
            self.client.post(self.uri + "resume")
            self.client.post(self.uri + "stop")
            self.wait_for("stopped")
        self.assertEqual(self.client.get(self.uri + "result").status_code, 404)

    def test_missing_weights_error_and_retry(self):
        self.upload()
        with patch("roadguardian.monitor.load_model", side_effect=ValueError("weights missing")):
            self.client.post(self.uri + "start")
            self.assertEqual(self.wait_for("error")["error"], "weights missing")
        self.client.post(self.uri + "start")
        self.wait_for("ready")
