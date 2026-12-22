"""Validate a complete, single-version PDF review before accepting or exporting."""

from typing import Any

from lxml import etree

from badgerdoc.models.extraction import Extraction

PDF_EDIT_TAG = "pdf-edit"


def review_snapshot(
    review: Extraction,
) -> tuple[dict[str, str], dict[int, dict[str, Any]]]:
    source = review.document
    total = (source.metadata or {}).get("total_pages")
    if not isinstance(total, int) or total < 1:
        raise ValueError("The PDF page count is unavailable.")

    layouts = {}
    renditions = source.child_documents.filter(tags__contains=["rendition"])
    for metadata in renditions.values_list("metadata", flat=True):
        number = (metadata or {}).get("page")
        layout = (metadata or {}).get("pdf_layout")
        if (
            not isinstance(number, int)
            or not 1 <= number <= total
            or number in layouts
            or not isinstance(layout, dict)
            or layout.get("status") != "ready"
            or not isinstance(layout.get("words"), list)
        ):
            raise ValueError("PDF field positions are unavailable.")
        layouts[number] = layout

    pages = dict(review.pages.values_list("page_number", "content"))
    if len(layouts) != total or layouts.keys() != pages.keys():
        raise ValueError("Some PDF pages are missing. Retry saving all pages.")

    values: dict[str, str] = {}
    for number, content in pages.items():
        expected = [
            word["text"]
            for word in layouts[number]["words"]
            if word.get("field")
        ]
        root = etree.HTML(content)
        fields = (
            root.findall(".//span[@data-pdf-field]")
            if root is not None
            else []
        )
        if [field.get("data-pdf-field") for field in fields] != expected:
            raise ValueError(f"Check the PDF fields on page {number}.")
        for name, field in zip(expected, fields):
            value = field.text or ""
            if len(field) or values.setdefault(name, value) != value:
                raise ValueError(f"Inconsistent PDF fields on page {number}.")

    changes = {name: value for name, value in values.items() if name != value}
    if not changes:
        raise ValueError("No changed PDF fields to export.")
    return changes, layouts
