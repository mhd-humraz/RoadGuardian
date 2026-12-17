"""Explicit, checksum-verified setup for local Phase 2 inference."""

from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from .dataset import fetch

MODEL_DIR = Path("weights")
RIDER = MODEL_DIR / "rider.onnx"
PLATE = MODEL_DIR / "plate.onnx"
OCR = MODEL_DIR / "english_g2.pth"
SOURCES = {
    RIDER: (
        "https://huggingface.co/2vhoc/helmet-detection-traffic/resolve/7e46b9388b05c497ed776026108b5ee7f08f0a41/stage2/mu_bien_so_stage2.onnx",
        "17856bd41584318cd4bdc8e4e49eb89593a8bdd93f98d55d31c9537505ded2ec",
    ),
    PLATE: (
        "https://huggingface.co/Murd0ck/LicensePlateDetector_YOLOv8n/resolve/7a255e44980db8152901d2316b7b112d4845812c/best.onnx",
        "7768567ac6cca56b7328fd4595796982cf8fbacb4cbd98e99d587a24e7c54e8f",
    ),
}
ARCHIVE = Path("work/english_g2.zip")


def setup():
    for path, (url, digest) in SOURCES.items():
        fetch(url, path, digest)
    fetch(
        "https://github.com/JaidedAI/EasyOCR/releases/download/v1.3/english_g2.zip",
        ARCHIVE,
        "1b5eaebf1c062de6205560c97ffcfa8dc0e6f413c340e8adc5cfc57e159f61ff",
    )
    with ZipFile(ARCHIVE) as archive:
        data = archive.read(OCR.name)
    if OCR.exists() and sha256(OCR.read_bytes()).digest() != sha256(data).digest():
        raise ValueError(f"Unexpected local OCR checkpoint: {OCR}")
    if not OCR.exists():
        OCR.write_bytes(data)
    print("Local helmet, plate and OCR weights verified.")


if __name__ == "__main__":
    setup()
