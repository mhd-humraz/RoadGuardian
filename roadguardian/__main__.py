"""Command-line entry point for local video, visibility review and fixtures."""

import argparse
import csv
import re
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from .core import CSV_FIELDS
from .fixture import FPS, FRAME_COUNT, HEIGHT, WIDTH, tracks_for_frame
from .tracking import CONFIG, load_model, measure_frames


@contextmanager
def output_log(output):
    """Publish a CSV only when processing and flushing both succeed."""
    if output is None:
        yield None
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as folder:
        temporary = Path(folder) / "tracks.csv"
        with temporary.open("x", encoding="utf-8", newline="") as handle:
            temporary.chmod(0o600)
            writer = csv.writer(handle)
            writer.writerow(CSV_FIELDS)
            yield writer
        temporary.replace(output)


def run(args, clip_id):
    label = "SYNTHETIC FIXTURE" if args.fixture else (
        "VISIBILITY REVIEW" if args.inspect else "YOLOv8 + ByteTrack"
    )
    video = display = None
    frames_done = rows_written = 0
    processing_fps = 0.0
    seen = set()
    output = None if args.inspect else (args.csv or Path("evidence") / f"{clip_id}.csv")

    try:
        model = None
        if args.fixture:
            width, height, fps = WIDTH, HEIGHT, FPS
            frames = ((index / fps, None) for index in range(FRAME_COUNT))
        else:
            from .vision import Video

            video = Video(args.video)
            width, height, fps = video.width, video.height, video.fps
            frames = video.frames()
            if not args.inspect:
                model = load_model(fps, args.config, args.device, args.weights)

        def detect(index, image):
            if args.fixture:
                return tracks_for_frame(index)
            return model.update(image) if model else ()

        print(f"{label} | {clip_id} | {width}x{height} | source FPS {fps:.2f}", flush=True)
        if not args.headless:
            from .display import Display

            display = Display(label, width, height, fps)
            print("Space pause/resume | N next frame while paused | Q or Esc quit", flush=True)
        with output_log(output) as writer:
            for frame in measure_frames(frames, detect):
                if output is not None:
                    writer.writerows(
                        track.csv_row(clip_id, frame.index, frame.timestamp) for track in frame.tracks
                    )
                seen.update(track.track_id for track in frame.tracks)
                rows_written += len(frame.tracks)
                frames_done += 1
                processing_fps = frame.processing_fps
                if display is not None and not display.show(
                    frame.image, frame.tracks, frame.timestamp, processing_fps, frame.elapsed
                ):
                    break

        print(f"Processed {frames_done} frames | processing FPS {processing_fps:.2f}")
        if output is not None:
            print(f"Distinct track IDs: {len(seen)}")
            print(f"Wrote {rows_written} track rows to {output}")
    finally:
        if video is not None:
            video.close()
        if display is not None:
            display.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--video", type=Path, help="Path to a local video file")
    source.add_argument("--fixture", action="store_true", help="Run with synthetic tracks")
    parser.add_argument("--inspect", action="store_true", help="Review source visibility without weights")
    parser.add_argument("--headless", action="store_true", help="Process without opening a window")
    parser.add_argument("--clip-id", help="Stable manifest clip ID, used in the CSV")
    parser.add_argument("--weights", type=Path, help="Local YOLOv8 .pt detection weights")
    parser.add_argument("--device", help="Override the configured device with cpu or cuda:N")
    parser.add_argument("--config", type=Path, default=CONFIG, help="Detector and tracker TOML")
    parser.add_argument("--csv", type=Path, help="Export path ending in .csv")
    args = parser.parse_args(argv)
    if args.inspect and (args.fixture or args.csv):
        parser.error("--inspect requires --video and cannot export a CSV")
    if args.csv and args.csv.suffix.lower() != ".csv":
        parser.error("--csv must end in .csv")
    if args.csv and args.video and args.csv.resolve() == args.video.resolve():
        parser.error("CSV output must differ from the video input")
    if args.fixture:
        clip_id = args.clip_id or "synthetic-fixture"
        if not clip_id.startswith("synthetic-"):
            parser.error("Fixture clip IDs must start with synthetic-")
    else:
        clip_id = args.clip_id or re.sub(r"[^a-zA-Z0-9_.-]+", "-", args.video.stem).strip(".-") or "clip"
        if clip_id.startswith("synthetic-") and not args.inspect:
            parser.error("The synthetic- clip ID prefix is reserved for fixtures")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", clip_id):
        parser.error("Clip IDs must start with a letter or digit and use only letters, digits, ., _ or -")
    try:
        run(args, clip_id)
    except KeyboardInterrupt:
        print("Interrupted. Use Q in the preview to export a partial run.", file=sys.stderr)
        return 130
    except Exception as error:  # noqa: BLE001 - report native library errors at the CLI boundary
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
