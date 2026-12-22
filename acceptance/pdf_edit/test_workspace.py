import re

import pytest
from outcomes import check_form
from playwright.sync_api import expect
from records import accepted, check_review, get, records, reviews, seed_ocr
from samples import FULL, OTHER, form, scan
from workspace import (
    accept,
    action,
    download,
    edit,
    expect_names,
    expect_overlay,
    field,
    filled,
    no_editing,
    turn,
    unavailable,
    viewer,
    visit,
)


def check_ocr_helper(page, key, version):
    expect(page.get_by_text("Independent OCR text")).to_be_visible()
    model = page.get_by_title("Select Model")
    expect(model).not_to_be_empty()
    page.get_by_role("button", name="Add block to context").click()
    reference = (
        f"/badgerdoc/document/{key}/extraction/{version}/page/1/"
        "(//div[@id='block_1_1'])"
    )
    page.get_by_role("button", name=f"Remove {reference}", exact=True).click()
    return model.inner_text()


@pytest.mark.parametrize("mode", ["dzi", "png"])
def test_scan_remains_viewable_without_editing(api, upload, workspace, mode):
    source = scan()
    key = upload(source)
    before = get(api, f"document/{key}/renditions/")
    page = workspace()
    visit(page, key, png_api=api if mode == "png" else None)
    expect(viewer(page)).to_be_visible()
    no_editing(page)
    turn(page, 2)
    page.locator("#viewer-zoom-in").click()
    page.get_by_title("Fit to page").click()
    expect(page.get_by_text("2 / 2", exact=True)).to_be_visible()
    assert download(page, original=True) == source
    no_editing(page)
    after = get(api, f"document/{key}/renditions/")
    assert {r["id"] for r in before} == {r["id"] for r in after}
    assert not reviews(api, key)


def test_edit_before_ocr_survives_blur_tabs_and_reload_as_draft(
    api, upload, workspace
):
    key = upload(form())
    assert get(api, "extractions/", document_id=key)["count"] == 0
    page = workspace()
    visit(page, key)
    expect(field(page)).to_have_count(2)
    expect(field(page).first).to_be_editable()
    expect(field(page, FULL)).to_be_editable()
    untouched = field(page, FULL).input_value()
    unavailable(filled(page))
    edit(page, "Ada", occurrence=1)
    expect_names(page, "Ada", 2)
    expect(field(page, FULL)).to_have_value(untouched)
    expect(page.get_by_role("tab", name="Agent")).to_have_attribute(
        "aria-selected", "true"
    )
    page.get_by_role("tab", name="Mineru OCR").click()
    expect(page.get_by_text("No data available")).to_be_visible()
    turn(page, 2)
    expect_names(page, "Ada", 1)
    expect(field(page, OTHER)).to_be_editable()
    page.get_by_role("tab", name="Agent").click()
    turn(page, 1, previous=True)
    page.reload()
    expect_names(page, "Ada", 2)
    expect(action(page, "Accept")).to_be_enabled()
    unavailable(filled(page))
    assert not accepted(api, key)
    assert any(
        row["status"] in ("Started", "In progress")
        for row in reviews(api, key)
    )
    assert not reviews(api, key, "mineru-mlx")
    version = accept(page, api, key)
    check_review(api, version, "Ada")


@pytest.mark.parametrize("mode", ["dzi", "png"])
def test_accepted_values_reopen_in_both_views_and_native_copy(
    api, upload, workspace, mode
):
    source = form()
    key = upload(source)
    page = workspace()
    visit(page, key)
    edit(page, "Ada", occurrence=1)
    version = accept(page, api, key)
    check_review(api, version, "Ada")

    # A new context cannot pass using a restored browser draft.
    reader = workspace()
    visit(reader, key, png_api=api if mode == "png" else None)
    expect_names(reader, "Ada", 2)
    expect_overlay(reader, "Ada", 2)
    turn(reader, 2)
    expect_names(reader, "Ada", 1)
    expect_overlay(reader, "Ada", 1)
    if mode == "png":
        unavailable(reader.get_by_role("button", name="Toggle drawing mode"))
    check_form(download(reader), "Ada")
    assert download(reader, original=True) == source
    assert accepted(api, key) == {version}


def test_revert_and_reaccept_keep_prior_values_and_ocr_isolated(
    api, upload, workspace
):
    key = upload(form())
    ocr, original = seed_ocr(api, key)
    page = workspace()
    visit(page, key)
    page.get_by_role("tab", name="Mineru OCR").click()
    model = check_ocr_helper(page, key, ocr)
    edit(page, "Ada")
    turn(page, 2)
    edit(page, "R42", OTHER)
    first = accept(page, api, key)
    blocks = check_review(api, first, "Ada", "R42")

    edit(page, "Eva")
    unavailable(filled(page))
    action(page, "Revert").click()
    expect_names(page, "Ada", 1)
    assert accepted(api, key) == {first}
    check_form(download(page), "Ada", "R42")

    edit(page, "Eva")
    second = accept(page, api, key)
    assert check_review(api, second, "Eva", "R42") == blocks
    check_review(api, first, "Ada", "R42")
    page.reload()
    expect_names(page, "Eva", 2)
    assert check_ocr_helper(page, key, ocr) == model
    expect(
        page.get_by_role("tab", name=re.compile("pdf[ -]?edit", re.I))
    ).to_have_count(0)
    assert [r["id"] for r in reviews(api, key, "mineru-mlx")] == [ocr]
    assert records(api, ocr, 1) == [original]
    check_form(download(page), "Eva", "R42")
