"""Browser actions. Keep provisional labels for the new controls here."""

import re
from urllib.parse import urlsplit

from playwright.sync_api import expect
from records import accepted, get
from samples import FULL, NAME, OTHER


def visit(page, key, count=2, *, png_api=None):
    if png_api is not None:
        original = get(png_api, f"document/{key}/rendition-page/1/")
        png_path = urlsplit(original["file"]).path
        page.route(
            f"**/document/{key}/dzi/", lambda route: route.fulfill(json=[])
        )

    def first_image(response):
        path = urlsplit(response.url).path
        if png_api is not None:
            return response.ok and path == png_path
        return (
            response.ok
            and f"/document/{key}/dzi/page/1/" in path
            and path.endswith(".png")
        )

    # The toolbar is clickable before the viewer has opened its first tile.
    with page.expect_response(first_image, timeout=30_000) as image:
        page.goto(f"/ui/documents/{key}")
    image.value.finished()
    expect(page.get_by_role("tab", name="Agent")).to_have_attribute(
        "aria-selected", "true"
    )
    expect(page.get_by_text(f"1 / {count}", exact=True)).to_be_visible()


def turn(page, number, count=2, *, previous=False):
    page.locator("#viewer-prev" if previous else "#viewer-next").click()
    expect(page.get_by_text(f"{number} / {count}", exact=True)).to_be_visible()


def viewer(page):
    return page.get_by_role("region", name="Document viewer")


def field(page, name=NAME):
    return page.get_by_role("textbox", name=name, exact=True)


def edit(page, value, name=NAME, occurrence=0):
    entry = field(page, name).nth(occurrence)
    expect(entry).to_be_editable()
    entry.fill(value)
    entry.press("Tab")


def action(page, verb):
    return page.get_by_role("button", name=f"{verb} PDF edits", exact=True)


def filled(page):
    return page.get_by_role("button", name=re.compile("download filled", re.I))


def download(page, *, original=False):
    button = (
        page.get_by_title("Download original file")
        if original
        else filled(page)
    )
    with page.expect_download(timeout=30_000) as event:
        button.click()
    return event.value.path().read_bytes()


def unavailable(control):
    if control.count():
        expect(control).to_be_disabled()


def no_editing(page):
    for token in (NAME, FULL, OTHER):
        for entry in field(page, token).all():
            expect(entry).not_to_be_editable()
    unavailable(filled(page))


def accept(page, api, key):
    unavailable(filled(page))
    before = accepted(api, key)
    action(page, "Accept").click()
    expect(filled(page)).to_be_enabled(timeout=30_000)
    after = accepted(api, key)
    assert before < after
    (version,) = after - before
    return version


def expect_names(page, value, count):
    expect(field(page)).to_have_count(count)
    for index in range(count):
        entry = field(page).nth(index)
        expect(entry).to_be_editable()
        expect(entry).to_have_value(value)


def expect_overlay(page, value, count):
    labels = viewer(page).get_by_text(value, exact=True)
    # Other pages may remain mounted outside the viewport. In these samples
    # the single match is on the final page, the pair on the first.
    if count == 1:
        expect(labels.last).to_be_in_viewport()
    else:
        for index in range(count):
            expect(labels.nth(index)).to_be_in_viewport()
