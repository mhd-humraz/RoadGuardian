"""Loopback account store. Run this module once to enrol the first administrator."""

import getpass
import hashlib
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr
from starlette.concurrency import run_in_threadpool

STORE = Path("evidence/accounts.sqlite3")
COOKIE = "roadguardian_session"
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
 name TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('admin','operator')),
 salt BLOB NOT NULL, digest BLOB NOT NULL, active INTEGER NOT NULL DEFAULT 1,
 failures INTEGER DEFAULT 0, locked INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions(
 token TEXT PRIMARY KEY, name TEXT REFERENCES users(name), expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS settings(
 id INTEGER PRIMARY KEY CHECK(id=1), hours INTEGER NOT NULL, preview_days INTEGER NOT NULL);
INSERT OR IGNORE INTO settings VALUES(1,8,0);
CREATE TABLE IF NOT EXISTS cameras(
 recording TEXT PRIMARY KEY, camera TEXT NOT NULL, conditions TEXT NOT NULL);
"""


@contextmanager
def store():
    STORE.parent.mkdir(parents=True, exist_ok=True)
    if not STORE.exists():
        STORE.touch(mode=0o600, exist_ok=True)
    with closing(sqlite3.connect(STORE)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='cameras'").fetchone():
            db.executescript(SCHEMA)
        with db:
            yield db


class Credentials(BaseModel):
    name: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{2,39}$")
    password: SecretStr = Field(min_length=12, max_length=128)


class NewUser(Credentials):
    role: Literal["admin", "operator"] = "operator"


class Policy(BaseModel):
    hours: int = Field(ge=1, le=24)
    preview_days: int = Field(ge=0, le=3650)


class Camera(BaseModel):
    camera: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,47}$")
    conditions: Literal["daylight", "rain", "low_light", "mixed"]


def derive(password, salt):
    return hashlib.scrypt(
        password.get_secret_value().encode(), salt=salt, n=2**15, r=8, p=3, maxmem=67108864
    )


def create(user, first=False):
    salt = secrets.token_bytes(16)
    digest = derive(user.password, salt)
    with store() as db:
        db.execute("BEGIN IMMEDIATE")
        if first and db.execute("SELECT 1 FROM users").fetchone():
            raise HTTPException(409, "The first administrator already exists.")
        try:
            db.execute(
                "INSERT INTO users(name,role,salt,digest) VALUES (?,?,?,?)",
                (user.name.lower(), user.role, salt, digest),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "That username is taken.") from exc


def token_hash(token):
    return hashlib.sha256(token.encode()).digest()


def lookup(token):
    with store() as db:
        row = db.execute(
            """SELECT name, role FROM sessions JOIN users USING(name)
            WHERE token=? AND expires>? AND active=1""",
            (token_hash(token), time.time()),
        ).fetchone()
        return dict(row) if row else None


async def protect(request: Request):
    path = request.url.path
    if getattr(request.app.state, "practice", False):
        if path.startswith(("/api/admin", "/api/auth/")) or path == "/api/import":
            raise HTTPException(403, "Unavailable during practice.")
        request.state.user = {"name": "Practice", "role": "practice"}
        return
    if path in ("/api/auth/login", "/api/auth/logout"):
        return
    token = request.cookies.get(COOKIE)
    user = await run_in_threadpool(lookup, token) if token else None
    request.state.user = user
    if not user and path != "/api/session":
        raise HTTPException(401, "Sign in to continue.")


def administrator(request: Request):
    if request.state.user["role"] != "admin":
        raise HTTPException(403, "Administrator access required.")


def policy():
    with store() as db:
        return dict(db.execute("SELECT hours,preview_days FROM settings").fetchone())


def router(source):
    api = APIRouter()
    admin = APIRouter(prefix="/api/admin", dependencies=[Depends(administrator)])

    @api.get("/api/session")
    def current(request: Request):
        return request.state.user

    @api.post("/api/auth/login")
    def login(credentials: Credentials, response: Response, request: Request):
        name = credentials.name.lower()
        with store() as db:
            db.execute("BEGIN IMMEDIATE")
            now = int(time.time())
            row = db.execute("SELECT * FROM users WHERE name=?", (name,)).fetchone()
            if row and row["locked"] > now:
                raise HTTPException(429, "Too many attempts. Try again in five minutes.")
            digest = derive(credentials.password, row["salt"] if row else bytes(16))
            if not row or not secrets.compare_digest(row["digest"], digest) or not row["active"]:
                if row:
                    failures = (row["failures"] + 1) % 5
                    db.execute(
                        "UPDATE users SET failures=?, locked=? WHERE name=?",
                        (failures, now + 300 if failures == 0 else 0, name),
                    )
                    db.commit()
                raise HTTPException(401, "Invalid username or password.")
            db.execute("UPDATE users SET failures=0,locked=0 WHERE name=?", (name,))
            token = secrets.token_urlsafe(32)
            ttl = db.execute("SELECT hours FROM settings").fetchone()[0] * 3600
            db.execute(
                "DELETE FROM sessions WHERE expires<=? OR token=?",
                (now, token_hash(request.cookies.get(COOKIE, ""))),
            )
            db.execute("INSERT INTO sessions VALUES(?,?,?)", (token_hash(token), name, now + ttl))
            response.set_cookie(
                COOKIE,
                token,
                max_age=ttl,
                httponly=True,
                samesite="strict",
                secure=request.url.scheme == "https",
            )
            return {"name": name, "role": row["role"]}

    @api.post("/api/auth/logout")
    def logout(request: Request, response: Response):
        with store() as db:
            db.execute(
                "DELETE FROM sessions WHERE token=?", (token_hash(request.cookies.get(COOKIE, "")),)
            )
        response.delete_cookie(COOKIE)
        return {"signedOut": True}

    @api.get("/api/cameras")
    def cameras(request: Request):
        if request.state.user["role"] == "practice":
            return {}
        with store() as db:
            return {r["recording"]: dict(r) for r in db.execute("SELECT * FROM cameras")}

    @admin.put("/cameras/{name}")
    def assign(name: str, camera: Camera):
        source(name)
        with store() as db:
            db.execute(
                "INSERT OR REPLACE INTO cameras VALUES(?,?,?)",
                (name, camera.camera, camera.conditions),
            )
        return camera

    @admin.get("/users")
    def users():
        with store() as db:
            return [dict(r) for r in db.execute("SELECT name,role,active FROM users ORDER BY name")]

    @admin.post("/users", status_code=201)
    def add(user: NewUser):
        create(user)
        return {"name": user.name.lower()}

    @admin.put("/users/{name}")
    def toggle(name: str, active: bool, request: Request):
        if name.lower() == request.state.user["name"]:
            raise HTTPException(409, "You cannot disable your own account.")
        with store() as db:
            if not db.execute("UPDATE users SET active=? WHERE name=?", (active, name)).rowcount:
                raise HTTPException(404, "Account unavailable.")
            db.execute("DELETE FROM sessions WHERE name=?", (name,))
        return {"active": active}

    @admin.get("/settings")
    def settings():
        return policy()

    @admin.put("/settings")
    def save(settings: Policy):
        with store() as db:
            db.execute(
                "UPDATE settings SET hours=?,preview_days=?",
                (settings.hours, settings.preview_days),
            )
        return settings

    api.include_router(admin)
    return api


if __name__ == "__main__":
    name = input("First administrator username (3–40 characters) ").strip()
    password = getpass.getpass("Password (12–128 characters) ")
    if password != getpass.getpass("Repeat password "):
        raise SystemExit("Passwords differ.")
    try:
        create(NewUser(name=name, password=password, role="admin"), first=True)
    except HTTPException as exc:
        raise SystemExit(exc.detail) from exc
    except ValueError as exc:
        raise SystemExit("Use a valid username and a 12–128 character password.") from exc
    print("Administrator created. Sign in on the local dashboard.")
