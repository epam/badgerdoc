"""Small synthetic PDFs for the workspace and independent download checks."""

from pathlib import Path

import pymupdf as pdf

NAME = "#customer_name"
FULL = "#customer_name_full"
OTHER = "#some_text"
LINK = "https://example.org/"
SIZE = (330, 204)


def new_page(doc):
    return doc.new_page(width=SIZE[0], height=SIZE[1])


def form(names=(NAME, NAME, NAME), other=OTHER):
    with pdf.open() as doc:
        page = new_page(doc)
        page.insert_text((20, 28), "Review copy", fontname="hebo", fontsize=14)
        page.draw_line((20, 38), (310, 38), color=(0, 0.3, 0.5))
        # One text-show instruction. A partial replacement can look successful.
        page.insert_text((20, 65), f"To: {names[0]}, CC: {names[1]}.")
        page.insert_text((20, 90), f"Long: {FULL}.")
        page.insert_text((20, 125), "Instructions", color=(0, 0.3, 0.5))
        page.insert_link(
            {
                "kind": pdf.LINK_URI,
                "from": pdf.Rect(20, 112, 80, 129),
                "uri": LINK,
            }
        )
        page.insert_text((20, 165), "Initials")
        field = pdf.Widget()
        field.field_name = "initials"
        field.field_type = pdf.PDF_WIDGET_TYPE_TEXT
        field.rect = pdf.Rect(70, 148, 150, 172)
        field.border_color = (0, 0.3, 0.5)
        field.border_width = 1
        page.add_widget(field)

        page = new_page(doc)
        page.insert_text((20, 28), "Delivery", fontname="hebo", fontsize=14)
        prefix = "For: " + names[2][:5]
        page.insert_text((20, 65), prefix, fontname="cour")
        x = 20 + pdf.get_text_length(prefix, fontname="cour", fontsize=11)
        page.insert_text((x, 65), names[2][5:] + ".", fontname="cobo")
        page.insert_text((20, 90), f"Reference: {other}.")
        return doc.tobytes()


def ledger(count, name=NAME, last=OTHER):
    """The repeated field forces a saved record on *every* page."""
    with pdf.open() as doc:
        for number in range(1, count + 1):
            page = doc.new_page(width=180, height=94)
            page.insert_text((10, 20), f"Record {number}")
            page.insert_text((10, 42), f"To: {name}.")
            if number == count:
                page.insert_text((10, 65), f"Final: {last}.")
        return doc.tobytes()


def readiness():
    with pdf.open() as doc:
        for text in (f"First: {NAME}", "No fields here", f"Last: {NAME}"):
            new_page(doc).insert_text((20, 65), text)
        return doc.tobytes()


def scan():
    with pdf.open(stream=form()) as source, pdf.open() as doc:
        for original in source:
            page = new_page(doc)
            page.insert_image(page.rect, pixmap=original.get_pixmap(dpi=144))
        return doc.tobytes()


def placement():
    with pdf.open() as doc:
        for angle in (0, 90, 180, 270):
            for crop in (False, True):
                page = new_page(doc)
                page.insert_text((60, 65), f"{angle} degrees, crop {crop}")
                page.insert_text((60, 102), f"To: {NAME}.", fontname="cour")
                if crop:
                    page.set_cropbox(pdf.Rect(35, 10, 315, 164))
                page.set_rotation(angle)
        return doc.tobytes()


if __name__ == "__main__":
    directory = Path(".cache/pdf-edit")
    directory.mkdir(exist_ok=True, parents=True)
    for create in (form, scan, readiness, placement):
        (directory / f"{create.__name__}.pdf").write_bytes(create())
    for size in (19, 20, 21):
        (directory / f"ledger-{size}.pdf").write_bytes(ledger(size))
