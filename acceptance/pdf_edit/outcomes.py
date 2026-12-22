"""Read the actual downloaded file and the independently fetched extraction."""

import re
from html.parser import HTMLParser

import pymupdf as pdf
from samples import FULL, LINK, OTHER, SIZE


def compact(text):
    # PDF readers infer different amounts of whitespace between positioned runs.
    return "".join(text.split())


def check_sentences(pages, name, other=OTHER):
    first, second = map(compact, pages)
    assert f"To:{name},CC:{name}." in first
    assert f"Long:{FULL}." in first
    assert f"For:{name}." in second
    assert f"Reference:{other}." in second
    assert first.count(name) == 2 and second.count(name) == 1
    # Hidden originals and extra replacements must also fail.
    assert re.findall(r"#[a-zA-Z_0-9]+", first) == [FULL]
    assert re.findall(r"#[a-zA-Z_0-9]+", second) == (
        [OTHER] if other == OTHER else []
    )


def check_form(data, name, other=OTHER):
    with pdf.open(stream=data) as doc:
        assert doc.is_pdf and len(doc) == 2
        for index, page in enumerate(doc):
            assert (page.rect.width, page.rect.height) == SIZE
            matches = page.search_for(name)
            assert len(matches) == (2 if index == 0 else 1)
            assert all(box.y0 < 65 < box.y1 for box in matches)
            if index == 0:
                assert not matches[0].intersects(matches[1])
        check_sentences([p.get_text(sort=True) for p in doc], name, other)
        first = doc[0]
        assert first.search_for("Instructions") and first.search_for(
            "Initials"
        )
        assert any(
            link.get("uri") == LINK
            and link["from"].intersects(first.search_for("Instructions")[0])
            for link in first.get_links()
        )
        assert any(
            path["rect"].width >= 285 and abs(path["rect"].y0 - 38) < 1
            for path in first.get_drawings()
        ), "Missing vector rule above recipients"
        (widget,) = first.widgets()
        assert widget.field_name == "initials"
        assert not widget.field_flags & pdf.PDF_FIELD_IS_READ_ONLY
        widget.field_value = "AB"
        widget.update()
        with pdf.open(stream=doc.tobytes()) as edited:
            edited_page = edited[0]
            assert next(edited_page.widgets()).field_value == "AB"


def check_ledger(data, count, name, last):
    with pdf.open(stream=data) as doc:
        assert len(doc) == count
        for number, page in enumerate(doc, 1):
            expected = f"Record{number}To:{name}."
            if number == count:
                expected += f"Final:{last}."
            assert compact(page.get_text(sort=True)) == expected


class PageText(HTMLParser):
    """Read text and reference IDs without counting placeholder metadata."""

    def __init__(self, content):
        super().__init__()
        self.text = ""
        self.blocks = []
        self.feed(content)
        self.close()

    def handle_data(self, data):
        self.text += data

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        block = attributes.get("data-block-id") or attributes.get("id", "")
        if block.startswith("block_") or "data-block-id" in attributes:
            self.blocks.append(block)
