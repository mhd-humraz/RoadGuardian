"""Geometric rules and workflow tests use authored tracks, never performance labels."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

from roadguardian import emergency, monitor, safety_api, web
from roadguardian.conditions import augment_training, enhance
from roadguardian.safety import Plane, Settings, analyze, check_clock, time_to_contact
from roadguardian.safety_demo import SETTINGS, draw, fixture


def alerts(log=None, **changes):
    return analyze(log or fixture(), Settings(**{**SETTINGS, **changes}), {7: 0})["events"]


class MotionTests(unittest.TestCase):
    def test_quadratic_contact(self):
        self.assertAlmostEqual(time_to_contact((0, 0), (3, 0), (10, 0), (-1, 0), 2), 2)
        for velocity in [(0, 0), (2, 0), (0, 3)]:
            self.assertIsNone(time_to_contact((0, 0), (0, 0), (10, 0), velocity, 2))
        self.assertIsNone(time_to_contact((0, 0), (5, 0), (10, 3), (0, 0), 2))

    def test_measured_area_and_validation(self):
        plane = Plane(Settings(**SETTINGS))
        self.assertIsNone(plane.project((0.01, 0.01)))
        np.testing.assert_allclose(plane.project((0.5, 0.5)), (20, 12), atol=0.001)
        for updates in ({"centre": [0.4, 0.7]}, {"verified": False}, {"corners": [[0.1, 0.1]] * 4}):
            with self.assertRaises(ValueError):
                Plane(Settings(**{**SETTINGS, **updates}))

    def test_three_different_screens_and_thresholds(self):
        results = alerts()
        (pet,) = [e for e in results if e["kind"] == "pet"]
        self.assertEqual(pet["tracks"], [1, 2])
        self.assertAlmostEqual(pet["seconds"], 0.65)
        self.assertTrue(any(e["kind"] == "ttc" and e["tracks"] == [3, 4] for e in results))
        (delay,) = [e for e in results if e["kind"] == "delay"]
        self.assertEqual(delay["tracks"], [7, 8])
        self.assertGreaterEqual(delay["seconds"], 3)
        self.assertFalse(
            [e for e in alerts(pet_s=0.5, direction="up") if e["kind"] in {"pet", "delay"}]
        )

    def test_gap_restarts_wait_and_invalidates_pet(self):
        log = fixture()
        log["frames"][28]["tracks"] = []
        self.assertFalse([e for e in alerts(log) if e["kind"] in {"pet", "delay"}])

    def test_no_automatic_ambulance_from_vehicle_class(self):
        result = analyze(fixture(), Settings(**SETTINGS), {})
        self.assertFalse([e for e in result["events"] if e["kind"] == "delay"])
        self.assertFalse([e for e in alerts(delay_s=6) if e["kind"] == "delay"])

    def test_timestamp_mismatch_and_duplicate(self):
        log = fixture()
        with patch("roadguardian.safety.subprocess.run") as probe:
            probe.return_value.stdout = "\n".join(str(i / 10) for i in range(60))
            check_clock("simulated", log)
            for t in [0.1, 0.292, float("nan")]:
                log["frames"][2]["time"] = t
                with self.assertRaises(ValueError):
                    check_clock("simulated", log)

    def test_conditions_and_training_isolation(self):
        image = np.full((96, 128, 3), 32, np.uint8)
        self.assertGreater(enhance(image, "low_light").mean(), image.mean())
        self.assertEqual(enhance(image, "rain").shape, image.shape)
        self.assertTrue((image == 32).all())
        for split in ("validation", "test", "unassigned"):
            with self.assertRaises(ValueError):
                augment_training(image, split, 1)
        a, b = augment_training(image, "train", 1), augment_training(image, "train", 1)
        for key in ("rain", "low_light"):
            np.testing.assert_equal(a[key], b[key])
            self.assertFalse(np.array_equal(image, a[key]))


class SafetyApiTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        for module, attr, value in (
            (web, "FOOTAGE", folder),
            (monitor, "RESULTS", folder),
            (safety_api, "HISTORY", folder / "safety.sqlite3"),
        ):
            mock = patch.object(module, attr, value)
            mock.start()
            self.addCleanup(mock.stop)
        self.log = fixture()
        self.path = folder / self.log["name"]
        writer = cv2.VideoWriter(str(self.path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (960, 540))
        for row in self.log["frames"]:
            writer.write(draw(row))
        writer.release()
        monitor.result_path(self.path).write_text(json.dumps(self.log))
        self.client = TestClient(web.app, base_url="http://localhost:3000")
        self.addCleanup(self.client.close)

    def scan(self, **changes):
        return self.client.post("/api/safety/scan/" + self.path.name, json={**SETTINGS, **changes})

    def test_separate_history_deduplicates_and_invalidates(self):
        history = "/api/safety/history"
        self.assertEqual(self.client.get(history).json(), [])
        first = self.scan()
        self.assertEqual(first.status_code, 200, first.text[:120])
        self.assertTrue(first.json()["synthetic"])
        self.assertTrue(first.json()["events"])
        self.assertEqual(self.scan(ambulance="off").status_code, 200)
        (record,) = self.client.get(history).json()
        self.assertEqual(record["ambulances"], [])
        self.assertNotIn("plate", record)
        self.assertFalse((self.path.parent / "review.sqlite3").exists())
        saved = "/api/safety/saved/" + self.path.name
        self.assertEqual(self.client.get(saved).json(), record)
        monitor.result_path(self.path).write_text('{"frames":[]}')
        self.assertIsNone(self.client.get(saved).json())

    def test_bad_survey_unknown_track_and_cross_origin(self):
        self.assertEqual(self.scan(verified=False).status_code, 422)
        self.assertEqual(self.scan(centre=[0.2, 0.5]).status_code, 422)
        self.assertEqual(self.scan(track_id=99).status_code, 422)
        self.assertEqual(
            self.client.get(
                "/api/safety/history", headers={"Origin": "https://example.org"}
            ).status_code,
            403,
        )
        self.assertEqual(self.client.get("/api/safety/history").json(), [])

    def test_model_matches_need_repeated_agreement(self):
        box = self.log["frames"][0]["tracks"][-1]["box"]
        with (
            patch.object(emergency, "load"),
            patch.object(emergency, "detections", return_value=[box]),
        ):
            self.assertEqual(emergency.identify(self.path, self.log), {8: 4})
        with (
            patch.object(emergency, "load"),
            patch.object(emergency, "detections", side_effect=[[box]] + [[]] * 30),
        ):
            self.assertEqual(emergency.identify(self.path, self.log), {})
