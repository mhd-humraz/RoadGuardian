"""Synthetic software checks. No model scores or real registrations are evaluated."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
from test_accounts import signed_client

from roadguardian import recognition, review, web
from roadguardian.monitor import result_path
from roadguardian.rules import (
    HelmetVotes,
    RedCrossings,
    SignalRule,
    light_state,
    masked_preview,
)

SIGNAL = {"signal": [[0, 0], [0.2, 0.2]], "line": [[0.2, 0.5], [0.8, 0.5]], "direction": "down"}
RED = np.zeros((100, 100, 3), np.uint8)
RED[:20, :20, 2] = 255


def frame(i, bottom, x=50):
    return {
        "time": i / 10,
        "tracks": [{"id": 2, "label": "motorcycle", "box": [x - 10, 10, x + 10, bottom]}],
    }


class RuleTests(unittest.TestCase):
    def test_signal_states(self):
        for color, state in [
            ((0, 0, 255), "red"),
            ((0, 200, 255), "amber"),
            ((0, 255, 0), "green"),
            ((220, 220, 220), "unknown"),
        ]:
            image = np.full_like(RED, color)
            self.assertEqual(light_state(image, SIGNAL["signal"]), state)
        with self.assertRaises(ValueError):
            SignalRule(**{**SIGNAL, "direction": "right"})

    def test_finite_directional_red_crossing(self):
        def run(positions, x=50, blank=-1):
            rule = RedCrossings(SignalRule(**SIGNAL))
            return [
                e
                for i, y in enumerate(positions)
                for e in rule.update(i, frame(i, y, x), RED if i != blank else RED * 0)
            ]

        self.assertEqual(len(run([30, 40, 56, 45, 55])), 1)
        self.assertFalse(run([30, 40, 56], x=90))
        self.assertFalse(run([70, 65, 45]))
        self.assertFalse(run([30, 40, 56], blank=1))
        self.assertFalse(run([30, 55]))
        self.assertFalse(run([30, 40] + [50] * 8 + [60]))

    def test_helmet_votes(self):
        rule = HelmetVotes()
        labels = ["no_helmet", "no_helmet", "uncertain"] + ["no_helmet"] * 5
        hits = [
            e.frame
            for i, label in enumerate(labels)
            if (e := rule.observe(2, i, i * 0.2, label, 0.8))
        ]
        self.assertEqual(hits, [5])
        for i in range(5):
            self.assertIsNone(rule.observe(3, i, i * 2, "no_helmet", 0.9))

    def test_one_person_cannot_match_two_bikes(self):
        with patch.object(recognition, "person_model") as model:
            boxes = model.return_value.predict.return_value.__getitem__.return_value.boxes
            boxes.xyxy.cpu.return_value.numpy.return_value = np.array([[34, 5, 67, 75]])
            pairs = recognition.riders(RED, [{"id": i, "box": [30, 40, 70, 90]} for i in (2, 3)])
            self.assertEqual(len(pairs), 1)
        self.assertEqual(recognition.classify(RED, [30, 40, 70, 90], None)[0], "uncertain")

    def test_repeated_malformed_plate_is_withheld(self):
        self.assertIsNone(recognition.consensus(["OZZOOOQ"] * 5))

    def test_ocr_requires_agreement(self):
        a, b = "KL01AB1234", "KL01AB1235"
        self.assertIsNone(recognition.consensus([None, a]))
        self.assertIsNone(recognition.consensus([b, a, b, a]))
        self.assertEqual(recognition.consensus([a, b, a, None]), a)

    def test_blur_and_encoding_failure(self):
        img = np.random.default_rng(11).integers(0, 256, (100, 100, 3), dtype=np.uint8)
        masked = masked_preview(img, [10, 10, 30, 30])
        result = cv2.imdecode(np.frombuffer(masked, np.uint8), cv2.IMREAD_COLOR)
        self.assertLess(result[300:, 300:].std(), 4)
        with patch("cv2.imencode", return_value=(False, None)):
            self.assertIsNone(masked_preview(img, [10, 10, 30, 30]))


class ReviewTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        for dotted, value in [
            ("roadguardian.web.FOOTAGE", root),
            ("roadguardian.monitor.RESULTS", root),
        ]:
            mock = patch(dotted, value)
            mock.start()
            self.addCleanup(mock.stop)
        self.clip = root / "test.mp4"
        writer = cv2.VideoWriter(str(self.clip), cv2.VideoWriter_fourcc(*"mp4v"), 10, (100, 100))
        for _ in range(6):
            writer.write(RED)
        writer.release()
        self.log = {
            "fps": 10,
            "frames": [frame(i, y) for i, y in enumerate([30, 40, 56, 64, 67, 74])],
        }
        result_path(self.clip).write_text(json.dumps(self.log))
        self.factory = review.database(root / "test.sqlite3")
        self.addCleanup(self.factory.kw["bind"].dispose)
        self.addCleanup(review.database.cache_clear)

        def session():
            with self.factory() as db:
                yield db

        web.app.dependency_overrides[review.session] = session
        self.addCleanup(web.app.dependency_overrides.pop, review.session)
        self.client = signed_client(self)
        self.addCleanup(self.client.close)
        self.flag = {"track_id": 2, "frame": 1, "kind": "helmet"}

    def post(self, path, code=200, **kwargs):
        response = self.client.post("/api/review/" + path, json=kwargs)
        self.assertEqual(response.status_code, code, response.text[:350])
        return response.json()

    def test_real_scan_pipeline_with_generated_red_lamp(self):
        data = self.post("scan/test.mp4", signal=SIGNAL)
        self.assertEqual(data["added"], 1)
        self.assertEqual(data["observations"]["red_frames"], 6)
        self.assertEqual(self.post("scan/test.mp4", signal=SIGNAL)["duplicates"], 1)
        copy = self.clip.with_name("copy.mp4")
        copy.write_bytes(self.clip.read_bytes())
        result_path(copy).write_text(json.dumps(self.log))
        self.assertEqual(self.post("scan/copy.mp4", signal=SIGNAL)["duplicates"], 1)
        (event,) = self.client.get("/api/review").json()
        self.assertEqual(
            (event["status"], event["frame"], event["kind"]), ("pending", 2, "red_light")
        )
        preview = self.client.get("/api/review/1/preview")
        self.assertEqual(preview.headers["content-type"], "image/jpeg")
        self.assertEqual(preview.headers["cache-control"], "no-store")

    def test_scan_with_stub_helmet_outputs(self):
        with (
            patch.object(recognition, "riders", return_value={}),
            patch.object(recognition, "classify", return_value=("no_helmet", 0.75)),
        ):
            data = self.post("scan/test.mp4", helmet=True)
            self.assertEqual(data["added"], 1)
            self.assertEqual(data["observations"]["no_helmet"], 3)

    def test_preview_retention_preserves_event(self):
        self.post("flag/test.mp4", **self.flag)
        path = "/api/review/1/preview"
        with self.factory() as db:
            db.get(review.Event, 1).created = "2000-01-01T00:00:00+00:00"
            db.commit()
        self.assertEqual(self.client.get(path).status_code, 200)
        self.client.put("/api/admin/settings", json={"hours": 8, "preview_days": 1})
        self.assertEqual(self.client.get(path).status_code, 204)
        self.assertEqual(self.client.get("/api/review").json()[0]["track_id"], 2)

    def test_manual_metadata_only_and_replaced_input(self):
        self.post("flag/test.mp4", 422, **{**self.flag, "track_id": 99})
        self.post("scan/test.mp4", 422)
        with patch("cv2.imencode", return_value=(False, None)):
            self.assertEqual(self.post("flag/test.mp4", **self.flag)["added"], 1)
        self.assertEqual(self.client.get("/api/review/1/preview").status_code, 204)
        with patch("roadguardian.review.plate_suggestion", return_value={"suggestion": None}):
            self.assertIsNone(self.post("1/ocr")["suggestion"])
        result_path(self.clip).write_text('{"frames":[]}')
        self.post("1/ocr", 409)
        self.clip.write_bytes(b"changed")
        self.post("1/ocr", 409)

    def test_review_gate_history_and_duplicate_simulation(self):
        self.post("flag/test.mp4", **self.flag)
        self.post("1/challan", 409, version=1)
        self.post("1/decision", 422, version=1, status="approved", plate="KL01AB1234")
        self.post("1/decision", 422, version=1, status="approved", verified=True, plate="")
        self.post("1/decision", version=1, status="deferred", note="unclear")
        self.post("1/decision", 409, version=1, status="rejected")
        self.post("1/decision", version=2, status="rejected")
        self.post("1/challan", 409, version=3)
        data = self.post(
            "1/decision", version=3, status="approved", verified=True, plate="kl-01 ab1234"
        )
        self.assertEqual(data["plate"], "KL01AB1234")
        self.assertEqual(len(data["history"]), 3)
        simulation = self.post("1/challan", version=4)
        self.assertEqual(simulation["simulation"], "SIM-000001")
        self.assertEqual(simulation, self.post("1/challan", version=4))
        self.post("1/decision", 409, version=5, status="rejected")
