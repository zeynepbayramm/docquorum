"""Text recognition for scans and photos, with Tesseract.

Besides the text, each page keeps a second version in which badly recognised words are
blanked out. A value found only in the first version was read, but not reliably, and the
review screen says so.
"""

import os
import shutil
from functools import lru_cache
from pathlib import Path

import pytesseract
from PIL import Image, ImageOps

UNCLEAR = "\u25af"
MINIMUM_CONFIDENCE = 60  # percent, as reported by Tesseract for each word
_LANGUAGES = ("tur", "eng")
_WINDOWS_PATH = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")
_LOCAL_LANGUAGES = Path("data/tessdata")  # filled by scripts/setup_ocr.cmd


class OcrUnavailable(RuntimeError):
    """Tesseract or its language data is not installed."""


def recognise(image: Image.Image) -> tuple[str, str]:
    """Return the text and the text with unclear words blanked out."""
    languages, options = _setup()
    image = ImageOps.autocontrast(ImageOps.exif_transpose(image).convert("L"))
    if image.width < 1600:  # small print needs about 200 dots per inch
        scale = 1600 / image.width
        image = image.resize((1600, round(image.height * scale)), Image.Resampling.LANCZOS)
    # Mode 4 expects one column of text in varying sizes. It keeps the cells of a table row
    # on one line, which the default mode often tears apart.
    data = pytesseract.image_to_data(
        image,
        lang="+".join(languages),
        config=f"--psm 4 {options}",
        output_type=pytesseract.Output.DICT,
    )
    lines: dict[tuple[int, int, int], list[tuple[str, float]]] = {}
    for index, word in enumerate(data["text"]):
        if word.strip():
            place = tuple(data[key][index] for key in ("block_num", "par_num", "line_num"))
            lines.setdefault(place, []).append((word.strip(), float(data["conf"][index])))
    text = "\n".join(" ".join(word for word, _ in line) for line in lines.values())
    clear = "\n".join(
        " ".join(word if confidence >= MINIMUM_CONFIDENCE else UNCLEAR for word, confidence in line)
        for line in lines.values()
    )
    return text, clear


@lru_cache(maxsize=1)
def _setup() -> tuple[tuple[str, ...], str]:
    if not shutil.which("tesseract") and os.name == "nt" and _WINDOWS_PATH.is_file():
        pytesseract.pytesseract.tesseract_cmd = str(_WINDOWS_PATH)
    options = ""
    if any(_LOCAL_LANGUAGES.glob("*.traineddata")):
        options = f"--tessdata-dir {_LOCAL_LANGUAGES.as_posix()}"
    try:
        installed = pytesseract.get_languages(config=options)
    except pytesseract.TesseractNotFoundError as error:
        raise OcrUnavailable("Tesseract is not installed.") from error
    languages = tuple(language for language in _LANGUAGES if language in installed)
    if not languages:
        raise OcrUnavailable("Tesseract has no Turkish or English language data.")
    return languages, options
