"""Synthetic tracks for checking software without footage or weights."""

from .core import Track

WIDTH, HEIGHT, FPS, FRAME_COUNT = 640, 360, 12.0, 48


def tracks_for_frame(frame):
    # The scores and IDs are authored values, independent of any model.
    return (
        Track(1, "motorcycle", 0.91, (30 + 5 * frame, 115, 93 + 5 * frame, 166)),
        Track(2, "car", 0.87, (500 - 6 * frame, 210, 600 - 6 * frame, 275)),
    )
