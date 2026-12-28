"""Turns the 30 evaluation documents into scans, in two qualities.

Each page becomes a picture that is slightly rotated, blurred, noisy and compressed. The
PDFs then contain no text, so everything has to go through text recognition. The recognised
text is stored next to them: the evaluation reads that file, and results do not depend on
which version of Tesseract a computer has.

Usage: python evaluation/make_scans.py
"""

import io
import json
import random
import shutil
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pypdfium2
from PIL import Image, ImageFilter

from docquorum.ingestion import read_document

HERE = Path(__file__).parent


@dataclass(frozen=True)
class Quality:
    resolution: int  # dots per inch
    rotation: float  # largest angle in degrees
    blur: float  # radius in pixels
    noise: float  # standard deviation, on a scale to 255
    contrast: float  # 1 keeps black ink black, lower values fade it
    jpeg: int


# "poor" was set on the development documents so that about 88% of the values survive text
# recognition. Below that, a person could not read the pages reliably either.
QUALITIES = {
    "good": Quality(resolution=200, rotation=0.4, blur=0.5, noise=8, contrast=0.9, jpeg=70),
    "poor": Quality(resolution=140, rotation=0.8, blur=0.8, noise=14, contrast=0.55, jpeg=40),
}


def scan(page: Image.Image, quality: Quality, rng: random.Random) -> Image.Image:
    angle = rng.uniform(-quality.rotation, quality.rotation)
    page = page.convert("L").rotate(angle, Image.Resampling.BICUBIC, fillcolor=255)
    page = page.filter(ImageFilter.GaussianBlur(quality.blur))
    pixels = 235 - (255 - np.asarray(page, dtype=np.float32)) * quality.contrast
    pixels += np.random.default_rng(rng.randrange(2**32)).normal(0, quality.noise, pixels.shape)
    buffer = io.BytesIO()
    Image.fromarray(pixels.clip(0, 255).astype(np.uint8)).save(buffer, "JPEG", quality=quality.jpeg)
    return Image.open(buffer)


def make(source: Path, target: Path, quality: Quality) -> None:
    folder = target / "pdfs"
    folder.mkdir(parents=True, exist_ok=True)
    labels = json.loads((source / "labels.json").read_text(encoding="utf-8"))
    recognised = {}
    for label in labels:
        rng = random.Random(f"{label['id']}{quality}")
        with pypdfium2.PdfDocument(source / label["file"]) as pdf:
            pages = [
                scan(page.render(scale=quality.resolution / 72).to_pil(), quality, rng)
                for page in pdf
            ]
        path = target / label["file"]
        pages[0].save(
            path,
            save_all=True,
            append_images=pages[1:],
            resolution=quality.resolution,
            quality=quality.jpeg,
        )
        recognised[label["id"]] = read_document(path).model_dump()
    shutil.copy(source / "labels.json", target / "labels.json")
    with (target / "recognised.json").open("w", encoding="utf-8", newline="\n") as file:
        json.dump(recognised, file, ensure_ascii=False, indent=1)
        file.write("\n")


if __name__ == "__main__":
    for name, quality in QUALITIES.items():
        make(HERE / "dataset", HERE / f"dataset_scan_{name}", quality)
        print(f"Wrote dataset_scan_{name}")
