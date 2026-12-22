"""Public Django API, independent of the browser cache and current tab."""

from outcomes import PageText, check_sentences
from samples import OTHER


def get(api, path, **params):
    result = api.get(path, params=params)
    assert result.ok, f"GET {path} failed ({result.status})"
    return result.json()


def reviews(api, key, tag="pdf-edit"):
    data = get(api, "extractions/", document_id=key, tags=tag)
    assert not data["next"], "Unexpected number of reviews on a new document"
    for row in data["results"]:
        assert row["document_id"] == key and tag in row["tags"]
    return data["results"]


def accepted(api, key):
    return {r["id"] for r in reviews(api, key) if r["status"] == "Completed"}


def records(api, version, count):
    rows = {}
    for number in range(1, (count + 19) // 20 + 1):
        batch = get(
            api,
            "extraction-pages/",
            extraction_id=version,
            page=number,
            page_size=20,
        )
        assert batch["count"] == count
        assert bool(batch["next"]) == (number * 20 < count)
        for row in batch["results"]:
            assert row["extraction_id"] == version
            rows[row["page_number"]] = row["content"]
    assert sorted(rows) == list(range(1, count + 1))
    return [rows[n] for n in sorted(rows)]


def check_review(api, version, name, other=OTHER):
    pages = [PageText(content) for content in records(api, version, 2)]
    check_sentences([p.text for p in pages], name, other)
    return [p.blocks for p in pages]


def seed_ocr(api, key):
    result = api.post(
        "extraction/",
        data={"document_id": key, "status": "Started", "tags": ["mineru-mlx"]},
    )
    assert result.status == 201
    version = result.json()["id"]
    content = (
        '<div class="ocr_page" id="page_1" title="bbox 0 0 1000 1000">'
        '<div class="ocr_carea" id="block_1_1" title="bbox 50 50 600 200">'
        "<p>Independent OCR text</p></div></div>"
    )
    result = api.post(
        "extraction-page/",
        data={"extraction_id": version, "page_number": 1, "content": content},
    )
    assert result.status == 201
    assert api.patch(f"extraction/{version}/", data={"status": "Completed"}).ok
    return version, content
