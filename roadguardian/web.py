"""Loopback-only interface to tracking and local review."""

import json
import os
import re
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import cv2
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import accounts
from .monitor import MAX_FRAMES, Monitor, result_path, track_csv
from .review import router
from .safety_api import router as safety_router
from .vision import Video

FOOTAGE = Path("footage")
DIST = Path("frontend/dist")
LIMIT = 256 * 1024 * 1024
monitor = Monitor()
app = FastAPI(dependencies=[Depends(accounts.protect)], title="RoadGuardian AI · Local tracking")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"])


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    if request.url.path.startswith(("/api/auth/", "/api/admin/users")):
        return JSONResponse(
            {"detail": "Use a valid username, role and 12–128 character password."}, status_code=422
        )
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def same_origin(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        return JSONResponse(
            {"detail": "Use the local dashboard to access this clip."}, status_code=403
        )
    if request.headers.get("sec-fetch-site") == "cross-site":
        return JSONResponse({"detail": "Local access only."}, status_code=403)
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    return response


def valid_name(name):
    return re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,92}\.(mp4|webm)", name, re.ASCII | re.IGNORECASE
    )


def source(name):
    path = FOOTAGE / name
    if not valid_name(name) or path.is_symlink() or not path.is_file():
        raise HTTPException(404, "Video is unavailable. Refresh the library.")
    return path


@app.get("/api/clips")
def clips():
    FOOTAGE.mkdir(exist_ok=True)
    paths = sorted(
        p for p in FOOTAGE.iterdir() if valid_name(p.name) and p.is_file() and not p.is_symlink()
    )
    return [
        {"name": p.name, "bytes": p.stat().st_size, "ready": result_path(p).exists()} for p in paths
    ]


@app.post("/api/import", status_code=201)
async def import_clip(name: str, request: Request):
    if not valid_name(name):
        raise HTTPException(
            400,
            "Use a short MP4 or WebM filename with letters, digits, dots, underscores or hyphens.",
        )
    FOOTAGE.mkdir(exist_ok=True)
    target = FOOTAGE / name
    if any(p.stem == target.stem for p in FOOTAGE.iterdir()):
        raise HTTPException(
            409, "That clip ID already exists. Choose it in the library or rename the new file."
        )
    with TemporaryDirectory(dir=FOOTAGE) as folder:
        temp = Path(folder) / name
        with temp.open("wb") as file:
            async for block in request.stream():
                if file.tell() + len(block) > LIMIT:
                    raise HTTPException(413, "Choose a clip under 256 MB or use the CLI.")
                file.write(block)
        with temp.open("rb") as file:
            header = file.read(12)
        if header[4:8] != b"ftyp" and header[:4] != bytes.fromhex("1a45dfa3"):
            raise HTTPException(422, "This file does not contain readable MP4 or WebM video.")
        try:
            with closing(Video(temp)) as video:
                if video.capture.get(cv2.CAP_PROP_FRAME_COUNT) > MAX_FRAMES:
                    raise HTTPException(422, f"Choose a shorter clip, up to {MAX_FRAMES} frames.")
        except (ValueError, cv2.error) as exc:
            raise HTTPException(422, "Cannot decode video. Try H.264 MP4 or VP9 WebM.") from exc
        if any(p.stem == target.stem for p in FOOTAGE.iterdir()):
            raise HTTPException(409, "That clip ID already exists.")
        try:
            os.link(temp, target)
        except FileExistsError as exc:
            raise HTTPException(409, "That clip already exists.") from exc
    return {"name": name}


@app.get("/api/clips/{name}/video")
def video(name: str):
    return FileResponse(source(name))


@app.get("/api/clips/{name}/result")
def results(name: str):
    path = result_path(source(name))
    if not path.exists():
        raise HTTPException(404, "Run tracking to build the log for this clip.")
    return FileResponse(path, media_type="application/json")


@app.get("/api/clips/{name}/csv")
def export(name: str):
    path = result_path(source(name))
    if not path.exists():
        raise HTTPException(404, "Run tracking before exporting.")
    data = json.loads(path.read_text())
    filename = data["clipId"] + ".csv"
    return Response(
        track_csv(data),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/job")
def job():
    return monitor.snapshot()


@app.post("/api/clips/{name}/{action}")
def control(name: str, action: Literal["start", "pause", "resume", "stop"]):
    try:
        if action == "start":
            monitor.start(source(name))
        else:
            monitor.control(name, action)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return monitor.snapshot()


app.include_router(accounts.router(source))
app.include_router(router(source))
app.include_router(safety_router(source))

app.mount("/", StaticFiles(directory=DIST, html=True, check_dir=False), name="monitor")

if __name__ == "__main__":
    import uvicorn

    if not (DIST / "index.html").is_file():
        raise SystemExit("Build the dashboard with npm run build --prefix frontend first.")
    uvicorn.run(app, host="127.0.0.1", port=3000, proxy_headers=False)
