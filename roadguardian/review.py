"""Single-operator, local review. Only a human decision can unlock a simulation."""

import json
import re
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from threading import Lock
from typing import Annotated, ClassVar, Literal

import cv2
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, UniqueConstraint, create_engine, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    selectinload,
    sessionmaker,
)
from sqlalchemy.orm.exc import StaleDataError

from .accounts import policy
from .dataset import checksum
from .monitor import result_path
from .recognition import REGISTRATION, plate_suggestion
from .scan import Flag, ScanOptions, manual, scan


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


class Base(DeclarativeBase):
    pass


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("digest", "track_id", "kind"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    digest: Mapped[str]
    track_digest: Mapped[str]
    name: Mapped[str]
    track_id: Mapped[int]
    frame: Mapped[int]
    seconds: Mapped[float]
    kind: Mapped[str]
    reason: Mapped[str]
    score: Mapped[float | None]
    source: Mapped[str]
    masked: Mapped[bytes | None] = mapped_column(deferred=True)
    status: Mapped[str] = mapped_column(default="pending")
    plate: Mapped[str] = mapped_column(default="")
    created: Mapped[str] = mapped_column(default=now)
    issued: Mapped[str | None]
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__: ClassVar = {"version_id_col": version}
    history: Mapped[list["Decision"]] = relationship(order_by="Decision.id")

    def public(self):
        return {
            "id": self.id,
            "name": self.name,
            "track_id": self.track_id,
            "kind": self.kind,
            "frame": self.frame,
            "seconds": self.seconds,
            "reason": self.reason,
            "score": self.score,
            "source": self.source,
            "created": self.created,
            "version": self.version,
            "status": self.status,
            "plate": self.plate,
            "issued": self.issued,
            "simulation": f"SIM-{self.id:06d}" if self.issued else None,
            "history": [
                {"status": d.status, "plate": d.plate, "note": d.note, "at": d.at}
                for d in self.history
            ],
        }


class Decision(Base):
    __tablename__ = "decisions"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"))
    status: Mapped[str]
    plate: Mapped[str]
    note: Mapped[str]
    at: Mapped[str] = mapped_column(default=now)


class Revision(BaseModel):
    version: int = Field(ge=1)


class Review(Revision):
    status: Literal["approved", "rejected", "deferred"]
    plate: str = Field(default="", max_length=20)
    note: str = Field(default="", max_length=500)
    verified: bool = Field(default=False, strict=True)


@lru_cache
def database(path=Path("evidence/review.sqlite3")):
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine("sqlite:///" + str(path), connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def session():
    with database()() as db:
        yield db


Database = Annotated[Session, Depends(session)]


def record(db, event_id):
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(404, "Review event unavailable.")
    return event


def log_for(path):
    cache = result_path(path)
    if not cache.exists():
        raise HTTPException(409, "Run tracking on this recording first.")
    return json.loads(cache.read_text())


def track_digest(log):
    return sha256(json.dumps(log["frames"], sort_keys=True).encode()).hexdigest()


def add_events(db, path, log, items, source):
    digest = checksum(path)
    tracking = track_digest(log)
    added = 0
    for item, preview in items:
        statement = (
            insert(Event)
            .values(
                digest=digest,
                track_digest=tracking,
                name=path.name,
                track_id=item.track_id,
                kind=item.kind,
                frame=item.frame,
                seconds=log["frames"][item.frame]["time"],
                reason=item.reason,
                source=source,
                score=item.score,
                masked=preview,
            )
            .on_conflict_do_nothing(index_elements=["digest", "track_id", "kind"])
        )
        added += db.execute(statement).rowcount
    db.commit()
    return {"added": added, "duplicates": len(items) - added}


def commit(db, event):
    try:
        db.commit()
    except StaleDataError as exc:
        raise HTTPException(409, "Another review changed this event. Refresh the queue.") from exc
    return event.public()


def check_version(event, request):
    if event.version != request.version or event.issued:
        raise HTTPException(409, "Event changed or simulation already issued. Refresh the queue.")


def expire_previews(db, request):
    if getattr(request.app.state, "practice", False):
        return
    days = policy()["preview_days"]
    if days:
        cutoff = (datetime.now(UTC) - timedelta(days=days)).isoformat(timespec="seconds")
        db.query(Event).filter(Event.created < cutoff, Event.masked.is_not(None)).update(
            {Event.masked: None}, synchronize_session=False
        )
        db.commit()


def router(source):
    api = APIRouter(prefix="/api/review")
    inference = Lock()

    def exclusive():
        if not inference.acquire(blocking=False):
            raise HTTPException(409, "Another scan or plate check is running.")
        try:
            yield
        except (ValueError, cv2.error) as exc:
            raise HTTPException(422, str(exc)) from exc
        finally:
            inference.release()

    @api.get("")
    def queue(db: Database, request: Request):
        expire_previews(db, request)
        events = db.scalars(
            select(Event).options(selectinload(Event.history)).order_by(Event.id.desc())
        )
        return [event.public() for event in events]

    @api.post("/scan/{name}", dependencies=[Depends(exclusive)])
    def analyze(name: str, options: ScanOptions, db: Database):
        path = source(name)
        log = log_for(path)
        items, counts = scan(path, log, options)
        return {**add_events(db, path, log, items, "scan"), "observations": counts}

    @api.post("/flag/{name}")
    def flag(name: str, request: Flag, db: Database):
        path = source(name)
        log = log_for(path)
        try:
            item = manual(path, log["frames"], request)
        except (ValueError, cv2.error) as exc:
            raise HTTPException(422, str(exc)) from exc
        return add_events(db, path, log, [item], "manual")

    @api.get("/{event_id}/preview")
    def preview(event_id: int, db: Database, request: Request):
        expire_previews(db, request)
        masked = record(db, event_id).masked
        if not masked:
            return Response(status_code=204)
        return Response(masked, media_type="image/jpeg")

    def original(event):
        path = source(event.name)
        if checksum(path) != event.digest:
            raise HTTPException(409, "The original recording has changed.")
        log = log_for(path)
        if track_digest(log) != event.track_digest:
            raise HTTPException(409, "Tracking changed. Check the original event before reviewing.")
        return path, log

    @api.get("/{event_id}/recording")
    def recording(event_id: int, db: Database):
        _, log = original(record(db, event_id))
        return log

    @api.post("/{event_id}/ocr", dependencies=[Depends(exclusive)])
    def ocr(event_id: int, db: Database):
        event = record(db, event_id)
        path, log = original(event)
        return plate_suggestion(path, log["frames"], event.track_id, event.frame)

    @api.post("/{event_id}/decision")
    def decide(event_id: int, request: Review, db: Database):
        event = record(db, event_id)
        check_version(event, request)
        plate = re.sub(r"[ -]", "", request.plate.upper())
        if plate and not re.fullmatch("[A-Z0-9]{1,12}", plate):
            raise HTTPException(422, "Enter up to 12 letters and digits.")
        if request.status == "approved":
            original(event)
            if not request.verified or not REGISTRATION.fullmatch(plate):
                raise HTTPException(
                    422, "Confirm the event and a standard Indian registration, e.g. KL01AB1234."
                )
        event.version += 1
        event.status = request.status
        event.plate = plate
        event.history.append(Decision(status=event.status, plate=plate, note=request.note.strip()))
        return commit(db, event)

    @api.post("/{event_id}/challan")
    def simulate(event_id: int, request: Revision, db: Database):
        event = record(db, event_id)
        if event.issued:
            return event.public()
        check_version(event, request)
        if event.status != "approved":
            raise HTTPException(409, "Human approval required for a simulation.")
        event.issued = now()
        return commit(db, event)

    return api
