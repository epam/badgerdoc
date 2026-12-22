import logging
import re
from typing import Any

from pdfplumber.page import Page

logger = logging.getLogger(__name__)

# Capture whitespace for reconstruction, but measure only the second group.
# A field and any adjacent punctuation need independent bounds.
WORD = re.compile(r"(\s*)((#[A-Za-z_][A-Za-z0-9_]*)|[^\s#]+|#)")
READING_DIRECTIONS = {
    0: ("ttb", "ltr"),
    90: ("rtl", "ttb"),
    180: ("btt", "rtl"),
    270: ("ltr", "btt"),
}


def _visible_box(page: Page) -> tuple[float, float, float, float]:
    # pdfplumber swaps axes for sideways pages but does not flip the crop
    # margins. The rasterizer applies the rotation to both text and margins.
    left, top, right, bottom = page.mediabox
    x0, y0, x1, y1 = page.cropbox
    if page.rotation in (180, 270):
        x0, x1 = left + right - x1, left + right - x0
    if page.rotation in (90, 180):
        y0, y1 = top + bottom - y1, top + bottom - y0
    return max(left, x0), max(top, y0), min(right, x1), min(bottom, y1)


def _words(page: Page, width: int, height: int) -> list[dict[str, Any]]:
    left, top, right, bottom = _visible_box(page)
    sx, sy = width / (right - left), height / (bottom - top)
    line_dir, char_dir = READING_DIRECTIONS[page.rotation]

    # Avoid an expensive deduplication pass unless a field may be overprinted.
    marks = [
        (round(char["x0"]), round(char["top"]))
        for char in page.chars
        if char["text"] == "#"
    ]
    if len(set(marks)) < len(marks):
        page = page.dedupe_chars()

    matches = page.search(
        WORD,
        main_group=2,
        return_chars=False,
        line_dir=line_dir,
        char_dir=char_dir,
        line_dir_rotated=line_dir,
        char_dir_rotated=char_dir,
        # Return matches in logical text order even on a rotated page.
        line_dir_render="ttb",
        char_dir_render="ltr",
    )
    words = []
    line = 1
    for match in matches:
        whitespace, text, field = match["groups"]
        if "\n" in whitespace:
            line += 1
        x0 = max(0, round((match["x0"] - left) * sx))
        y0 = max(0, round((match["top"] - top) * sy))
        x1 = min(width, round((match["x1"] - left) * sx))
        y1 = min(height, round((match["bottom"] - top) * sy))
        if x1 <= x0 or y1 <= y0:
            continue
        if "\x00" in text:
            raise ValueError("Invalid character for JSON storage")
        word = {"text": text, "line": line, "bbox": [x0, y0, x1, y1]}
        if field:
            word["field"] = True
        if whitespace and "\n" not in whitespace:
            word["space"] = True
        words.append(word)
    return words


def pdf_layout(page: Page, width: int, height: int) -> dict[str, Any]:
    """Keep the rendered image usable even if text extraction fails."""
    try:
        words = _words(page, width, height)
        status = "ready"
    except Exception as exc:
        logger.warning(
            "PDF layout failed on page %s (%s)",
            page.page_number,
            type(exc).__name__,
        )
        words = []
        status = "failed"
    return {
        "status": status,
        "width": width,
        "height": height,
        "rotation": page.rotation,
        "words": words,
    }
