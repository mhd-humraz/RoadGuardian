"""Check recording-level splits. Downloads run only with an explicit setup flag."""

import argparse
import csv
import hashlib
import os
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

SPLITS = ("train", "validation", "test")
PUBLIC = Path("docs/public-recordings.csv")
BANGKOK = "https://upload.wikimedia.org/wikipedia/commons/a/a9/Bangkok_Traffic_During_Enduring_Partners_26_%281009429%29.webm"
BANGKOK_HASH = "1ac2a7029d369a92f737ee96e051c67a97ce30ac31325354cb6facd66fc529de"


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(url, destination, digest):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if checksum(destination) != digest:
            raise ValueError(f"Existing file differs from published source: {destination}")
        return
    with TemporaryDirectory(dir=destination.parent) as folder:
        temp = Path(folder) / destination.name
        subprocess.run(
            ["curl", "-fLsS", "--retry", "2", "--max-time", "180", url, "-o", temp], check=True
        )
        if checksum(temp) != digest:
            raise ValueError(f"Unexpected download checksum: {destination}")
        os.link(temp, destination)


def prepare_demo():
    source = Path("work/bangkok.webm")
    target = Path("footage/bangkok-001.mp4")
    if target.exists():
        print(f"Using existing {target}")
        return
    fetch(BANGKOK, source, BANGKOK_HASH)
    target.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as folder:
        temp = Path(folder) / target.name
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-threads",
                "2",
                "-i",
                source,
                "-t",
                "8",
                "-an",
                "-c:v",
                "libx264",
                "-threads",
                "2",
                "-pix_fmt",
                "yuv420p",
                temp,
            ],
            check=True,
        )
        os.link(temp, target)


def validate(rows):
    """Require provenance for every assigned clip and forbid cross-split duplicates."""
    from .vision import Video

    groups = {}
    ids = set()
    counts = Counter()
    for row in rows:
        required = (
            "clip_id",
            "recording_id",
            "local_path",
            "permission_status",
            "permission_reference_local",
            "split",
        )
        if any(row.get(field) is None for field in required):
            raise ValueError(
                "Malformed manifest. Check the header and row lengths against the template."
            )
        clip_id = row["clip_id"].strip()
        if not clip_id or clip_id in ids:
            raise ValueError(f"Missing or repeated clip ID: {clip_id}")
        ids.add(clip_id)
        split = row["split"].strip()
        if split == "unassigned":
            continue
        if split not in SPLITS:
            raise ValueError(f"{clip_id}: invalid split {split}")
        if (
            row["permission_status"] not in ("authorized", "licensed", "public-domain")
            or not row["permission_reference_local"].strip()
        ):
            raise ValueError(f"{clip_id}: permission and reference required")
        recording = row["recording_id"].strip()
        if not recording:
            raise ValueError(f"{clip_id}: recording ID required")
        path = Path(row["local_path"])
        digest = checksum(path)
        if row.get("sha256") and row["sha256"] != digest:
            raise ValueError(f"{clip_id}: checksum mismatch")
        for key in (("recording", recording), ("content", digest)):
            if groups.setdefault(key, split) != split:
                raise ValueError(f"{clip_id}: {key[0]} appears in multiple splits")
        video = Video(path)
        video.close()
        counts[split] += 1
    missing = set(SPLITS) - counts.keys()
    if missing:
        raise ValueError(f"Missing split(s): {', '.join(sorted(missing))}")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--demo", action="store_true", help="Fetch the unassigned Bangkok demo")
    options.add_argument(
        "--prepare-public", action="store_true", help="Fetch and verify three public recordings"
    )
    options.add_argument("--manifest", type=Path, default=PUBLIC, help="Local CSV to verify")
    args = parser.parse_args()
    try:
        if args.demo:
            prepare_demo()
            return
        with args.manifest.open(newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        if args.prepare_public:
            for row in rows:
                fetch(row["url"], Path(row["local_path"]), row["sha256"])
        counts = validate(rows)
        print("Verified recording splits:", dict(counts))
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
