import re
from io import BytesIO

from pdfminer.cmapdb import IdentityCMap
from pdfminer.pdffont import PDFUnicodeNotDefined
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ByteStringObject, TextStringObject

from .errors import PdfEditError
from .reader import read_pages


def _at_position(page, layout, glyphs, box):
    """Compare the source token midpoint to the rotated, cropped PNG."""
    mx, my, right, top = page.mediabox
    cx, cy, cr, ct = page.cropbox
    x0, y0 = max(mx, cx), max(my, cy)
    x1, y1 = min(right, cr), min(top, ct)
    x = ((glyphs[0].x0 + glyphs[-1].x1) / 2 + mx - x0) / (x1 - x0)
    y = (y1 - my - (glyphs[0].y0 + glyphs[0].y1) / 2) / (y1 - y0)
    for _ in range(page.rotate // 90):
        x, y = 1 - y, x
    left, top, right, bottom = box
    return (
        left <= x * layout["width"] <= right
        and top <= y * layout["height"] <= bottom
    )


def _adjacent(previous, current):
    # A new text instruction can continue the word or start a new line.
    return (
        abs(previous.matrix[5] - current.matrix[5]) <= 3
        and abs(previous.x1 - current.x0) <= 3
    )


def _find_edits(number, page, chars, layout, values):
    fields = [
        word
        for word in layout["words"]
        if word.get("field") and word["text"] in values
    ]
    edits = {}
    for start, char in enumerate(chars):
        if char.get_text() != "#":
            continue
        end = start + 1
        while (
            end < len(chars)
            and _adjacent(chars[end - 1], chars[end])
            and re.fullmatch(r"[a-zA-Z_0-9]", chars[end].get_text())
        ):
            end += 1
        name = "".join(c.get_text() for c in chars[start:end])
        if name not in values:
            continue
        for field in fields:
            if field["text"] == name and _at_position(
                page, layout, chars[start:end], field["bbox"]
            ):
                fields.remove(field)
                edits[start] = (name, values[name])
                break
        else:
            raise PdfEditError(
                f"Page {number}, {name} has an unexpected position."
            )
    if fields:
        raise PdfEditError(
            f"Page {number}, {fields[0]['text']} could not be located "
            "in the original PDF."
        )
    return edits


def _encode_value(page_number, token, value, font):
    """Encode using the original font. Never substitute missing glyphs."""
    width = 2 if font.is_multibyte() else 1
    codes = range(256) if width == 1 else font.unicode_map.cid2unichr
    needed = set(value)
    encoding = {}
    for cid in codes:
        try:
            char = font.to_unichr(cid)
        except PDFUnicodeNotDefined:
            continue
        if char in needed and font.char_width(cid) > 0:
            encoding.setdefault(char, cid.to_bytes(width))
    if not value.isprintable() or encoding.keys() != needed:
        raise PdfEditError(
            f"Page {page_number}, {token} cannot display every character "
            "in its original font. Try a different value."
        )
    return b"".join(encoding[char] for char in value)


def _text_operands(stream):
    for args, operator in stream.operations:
        if operator == b"TJ":
            for index, item in enumerate(args[0]):
                if isinstance(item, (TextStringObject, ByteStringObject)):
                    yield args[0], index
        elif operator in (b"Tj", b"'", b'"'):
            yield args, -1


def _write_page(number, page, chars, strings, edits):
    stream = page.get_contents()
    cursor = skip_until = 0
    for (args, index), (font, raw) in zip(
        _text_operands(stream), strings, strict=True
    ):
        if raw != args[index].original_bytes:
            raise PdfEditError(f"Page {number} has ambiguous text encoding.")
        if font.is_multibyte() and not isinstance(font.cmap, IdentityCMap):
            raise PdfEditError(f"Page {number} uses an unsupported font.")
        width = 2 if font.is_multibyte() else 1
        end = cursor + len(raw) // width
        output = bytearray()
        for pos in range(cursor, end):
            if pos < skip_until:
                continue
            if pos not in edits:
                offset = (pos - cursor) * width
                output.extend(raw[offset : offset + width])
                continue
            token, value = edits[pos]
            skip_until = pos + len(token)
            # When a field crosses positioned runs, keep its punctuation
            # attached to the new value instead of leaving it at the old x.
            if skip_until >= end:
                while (
                    skip_until < len(chars)
                    and _adjacent(chars[skip_until - 1], chars[skip_until])
                    and chars[skip_until].get_text() in ".,;:!?)]"
                ):
                    value += chars[skip_until].get_text()
                    skip_until += 1
            try:
                output.extend(_encode_value(number, token, value, font))
            except PdfEditError:
                raise
            except Exception:
                raise PdfEditError(
                    f"Page {number}, {token} could not be written. "
                    "Please retry."
                ) from None
        args[index] = ByteStringObject(bytes(output))
        cursor = end
    if cursor != len(chars):
        raise PdfEditError(f"Page {number} has inconsistent text positions.")
    page.replace_contents(stream)


def _expected_page(chars, edits):
    # Release the parser's glyph objects and graphics state after each page.
    fields = {}
    for start, (token, value) in edits.items():
        width = chars[start + len(token) - 1].x1 - chars[start].x0
        fields[start] = (token, value, width, chars[start].matrix[5])
    return [c.get_text() for c in chars], fields


def _verify_page(number, expected, fields, edited):
    """Check all glyphs, including unchanged text and every repeated name."""
    actual = [c.get_text() for c in edited]
    before = after = 0
    for start, (token, value, width, baseline) in fields.items():
        prefix = expected[before:start]
        end = after + len(prefix)
        inserted = edited[end : end + len(value)]
        if (
            actual[after:end] != prefix
            or actual[end : end + len(value)] != list(value)
            or any(abs(c.matrix[5] - baseline) > 0.1 for c in inserted)
        ):
            raise PdfEditError(
                f"Page {number}, {token} failed verification. Please retry."
            )
        before = start + len(token)
        after = end + len(value)
        if inserted and inserted[-1].x1 - inserted[0].x0 > width + 0.1:
            raise PdfEditError(
                f"Page {number}, {token} does not fit. Try a shorter value."
            )
    if actual[after:] != expected[before:]:
        raise PdfEditError(f"Page {number} failed text verification.")


def _export_pdf(source, values, layouts):
    reader = PdfReader(BytesIO(source))
    if not re.fullmatch(r"%PDF-\d\.\d", reader.pdf_header):
        raise PdfEditError("The original PDF header is invalid.")
    writer = PdfWriter(clone_from=reader)
    writer.pdf_header = reader.pdf_header
    count = len(writer.pages)
    if set(layouts) != set(range(1, count + 1)) or any(
        layout["status"] != "ready" for layout in layouts.values()
    ):
        raise PdfEditError("Wait for all pages to finish and try again.")

    checks = []
    seen = set()
    for number, (page, chars, strings) in enumerate(read_pages(source), 1):
        edits = _find_edits(number, page, chars, layouts[number], values)
        if edits:
            _write_page(
                number, writer.pages[number - 1], chars, strings, edits
            )
            seen.update(name for name, _ in edits.values())
        checks.append(_expected_page(chars, edits))
    if seen != set(values) or len(checks) != count:
        raise PdfEditError("The PDF does not match the saved field positions.")

    output = BytesIO()
    writer.write(output)
    result = output.getvalue()
    for number, ((expected, fields), (_, actual, _)) in enumerate(
        zip(checks, read_pages(result), strict=True), 1
    ):
        _verify_page(number, expected, fields, actual)
    return result


def export_pdf(
    source: bytes, values: dict[str, str], layouts: dict[int, dict]
) -> bytes:
    """Generate and verify a native copy without touching the source file."""
    try:
        return _export_pdf(source, values, layouts)
    except PdfEditError:
        raise
    except Exception:
        # Parser exceptions can contain raw document text.
        raise PdfEditError(
            "The PDF could not be written and verified. Please retry."
        ) from None
