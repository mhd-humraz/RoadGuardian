"""Local prevention history has no link to decisions, plates or simulated receipts."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

import cv2
from fastapi import APIRouter, Depends, HTTPException

from .conditions import compare
from .dataset import checksum
from .emergency import identify
from .review import log_for, track_digest
from .safety import Plane, Settings, analyze, check_clock

HISTORY = Path("evidence/safety.sqlite3")


def history():
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(HISTORY, check_same_thread=False)) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS scans (digest TEXT PRIMARY KEY, tracks TEXT, report TEXT)"
        )
        yield db


SafetyDB = Annotated[sqlite3.Connection, Depends(history)]


def router(source):
    api = APIRouter(prefix="/api/safety")
    lock = Lock()

    def exclusive():
        if not lock.acquire(blocking=False):
            raise HTTPException(409, "A safety check is already in progress.")
        try:
            yield
        except (ValueError, cv2.error) as exc:
            raise HTTPException(422, str(exc)) from exc
        finally:
            lock.release()

    @api.get("/history")
    def reports(db: SafetyDB):
        rows = db.execute("SELECT report FROM scans ORDER BY rowid DESC")
        return [json.loads(row[0]) for row in rows]

    @api.post("/compare/{name}", dependencies=[Depends(exclusive)])
    def comparison(name: str, condition: Literal["rain", "low_light"]):
        path = source(name)
        log = log_for(path)
        if log.get("synthetic"):
            raise ValueError("Use a real authorized recording for paired detection counts.")
        return compare(path, log, condition)

    @api.post("/scan/{name}", dependencies=[Depends(exclusive)])
    def scan(name: str, cfg: Settings, db: SafetyDB):
        path = source(name)
        log = log_for(path)
        Plane(cfg)
        digest = checksum(path)
        tracking = track_digest(log)
        check_clock(path, log)
        ids = {}
        if cfg.ambulance == "manual":
            if not any(
                t["id"] == cfg.track_id and t["label"] != "motorcycle"
                for frame in log["frames"]
                for t in frame["tracks"]
            ):
                raise ValueError("Select an existing ambulance track.")
            ids = {cfg.track_id: 0}
        elif cfg.ambulance == "model":
            ids = identify(path, log)
        result = analyze(log, cfg, ids)
        if not result["qualified"]:
            raise ValueError(
                "No continuous tracks in the marked area. Check the calibration and clip."
            )
        if checksum(path) != digest or tracking != track_digest(log_for(path)):
            raise HTTPException(409, "The recording or tracks changed during the scan. Try again.")
        report = {
            **result,
            "name": name,
            "settings": cfg.model_dump(),
            "synthetic": bool(log.get("synthetic")),
            "saved": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        # One latest report per source avoids inflating trend counts on repeat scans.
        with db:
            db.execute(
                "INSERT OR REPLACE INTO scans VALUES (?,?,?)",
                (digest, tracking, json.dumps(report)),
            )
        return report

    @api.get("/saved/{name}")
    def saved(name: str, db: SafetyDB):
        path = source(name)
        row = db.execute(
            "SELECT tracks,report FROM scans WHERE digest=?", (checksum(path),)
        ).fetchone()
        if not row or row[0] != track_digest(log_for(path)):
            return None
        return json.loads(row[1])

    return api
