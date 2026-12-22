"""Exercise the browser against real conversions, saves and paginated reads."""

import re

import pytest
from outcomes import PageText, check_form, check_ledger, compact
from playwright.sync_api import expect
from records import accepted, check_review, get, records, reviews
from samples import OTHER, form, ledger, readiness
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
    visit,
)


def test_missing_middle_page_blocks_edits_until_zero_match_result(
    api, upload, workspace
):
    key = upload(readiness())
    page = workspace()
    path = f"document/{key}/renditions/"
    rows = get(api, path)
    by_page = {row["metadata"]["page"]: row for row in rows}
    assert sorted(by_page) == [1, 2, 3]
    incomplete = [by_page[1], by_page[3], by_page[1]]
    # Keep DZI intact. Repeat page 1 so the raw count is misleading.
    pattern = f"**/badgerdoc/{path}"
    page.route(pattern, lambda route: route.fulfill(json=incomplete))
    with page.expect_response(pattern, timeout=30_000):
        visit(page, key, 3)
    no_editing(page)
    turn(page, 3, 3, previous=True)
    no_editing(page)
    turn(page, 1, 3)
    assert not reviews(api, key)
    page.unroute(pattern)
    expect(field(page)).to_be_editable(timeout=30_000)
    edit(page, "Ada")
    turn(page, 3, 3, previous=True)
    expect_names(page, "Ada", 1)


@pytest.mark.parametrize("recovery", ["retry", "revert", "change-document"])
def test_failed_second_write_never_publishes_a_partial_review(
    api, upload, workspace, recovery
):
    key = upload(form())
    page = workspace()
    visit(page, key)
    edit(page, "Ada")
    first = accept(page, api, key)
    failures = []

    def fail_second(route):
        if (
            route.request.method in {"POST", "PATCH"}
            and route.request.post_data_json["page_number"] == 2
        ):
            failures.append(route.request.method)
            route.fulfill(status=503, json={"error": "Page 2 unavailable"})
        else:
            route.fallback()

    pattern = "**/badgerdoc/extraction-page/"
    page.route(pattern, fail_second)
    edit(page, "Eva")
    action(page, "Accept").click()
    expect(
        page.get_by_text(re.compile("fail|error|unavailable", re.I)).first
    ).to_be_visible()
    assert failures, "The page 2 fault did not fire"
    unavailable(filled(page))
    assert accepted(api, key) == {first}
    check_review(api, first, "Ada")
    # Prove the fault really left a persisted first page in a pending review.
    (partial,) = [
        r["id"]
        for r in reviews(api, key)
        if r["status"] in ("Started", "In progress")
    ]
    assert "Eva" in PageText(records(api, partial, 1)[0]).text
    page.unroute(pattern)

    if recovery == "retry":
        expect_names(page, "Eva", 2)
        second = accept(page, api, key)
        check_review(api, second, "Eva")
        check_form(download(page), "Eva")
        return

    if recovery == "change-document":
        other_key = upload(form())
        visit(page, other_key)
        edit(page, "Bea")
        other = accept(page, api, other_key)
        check_review(api, other, "Bea")
        check_form(download(page), "Bea")
        assert accepted(api, key) == {first}
        visit(page, key)
        expect(field(page).first).to_have_value(re.compile("^(Ada|Eva)$"))
    if recovery == "revert" or field(page).first.input_value() == "Eva":
        action(page, "Revert").click()
    expect_names(page, "Ada", 2)
    turn(page, 2)
    edit(page, "R42", OTHER)
    second = accept(page, api, key)
    check_review(api, second, "Ada", "R42")
    assert partial not in accepted(api, key)
    check_form(download(page), "Ada", "R42")


@pytest.mark.parametrize("count", [19, 20, 21])
def test_last_saved_record_survives_reload_and_export(
    api, upload, workspace, count
):
    key = upload(ledger(count))
    page = workspace()
    visit(page, key, count)
    edit(page, "Ada")
    turn(page, count, count, previous=True)
    expect_names(page, "Ada", 1)
    edit(page, "R42", OTHER)
    version = accept(page, api, key)
    for n, content in enumerate(records(api, version, count), 1):
        text = compact(PageText(content).text)
        assert f"Record{n}To:Ada." in text
        if n == count:
            assert "Final:R42." in text

    reader = workspace()
    visit(reader, key, count)
    expect_names(reader, "Ada", 1)
    turn(reader, count, count, previous=True)
    expect(field(reader, OTHER)).to_have_value("R42")
    expect_overlay(reader, "R42", 1)
    check_ledger(download(reader), count, "Ada", "R42")


def test_open_reader_never_exports_a_different_review(api, upload, workspace):
    key = upload(form())
    editor = workspace()
    visit(editor, key)
    edit(editor, "Ada")
    first = accept(editor, api, key)

    reader = workspace()
    visit(reader, key)
    expect_names(reader, "Ada", 2)
    expect_overlay(reader, "Ada", 2)

    edit(editor, "Eva")
    second = accept(editor, api, key)
    check_review(api, first, "Ada")
    check_review(api, second, "Eva")
    # Either keep the open version or refresh the entire document together.
    visible = field(reader).first.input_value()
    assert visible in ("Ada", "Eva")
    expect_names(reader, visible, 2)
    expect_overlay(reader, visible, 2)
    turn(reader, 2)
    expect_names(reader, visible, 1)
    expect_overlay(reader, visible, 1)
    check_form(download(reader), visible)

    reader.reload()
    expect_names(reader, "Eva", 2)
    expect_overlay(reader, "Eva", 2)
    check_form(download(reader), "Eva")


def test_failed_export_retries_without_another_accept(api, upload, workspace):
    source = form()
    key = upload(source)
    page = workspace()
    visit(page, key)
    edit(page, "Ada")
    version = accept(page, api, key)

    # Break delivery independently of the (as yet unchosen) native writer.
    downloads = []
    page.on("download", downloads.append)
    page.context.set_offline(True)
    try:
        filled(page).click()
        expect(
            page.get_by_text(
                re.compile(r"failed|unavailable|could not|retry", re.I)
            ).first
        ).to_be_visible(timeout=30_000)
    finally:
        page.context.set_offline(False)
    assert not downloads
    assert accepted(api, key) == {version}
    assert download(page, original=True) == source
    assert len(downloads) == 1
    page.reload()
    expect_names(page, "Ada", 2)
    check_form(download(page), "Ada")
    check_review(api, version, "Ada")
    assert accepted(api, key) == {version}
