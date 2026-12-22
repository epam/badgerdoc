"""Real, local Django and conversion workers. No credentials in artifacts."""

import os
import time
from pathlib import Path
from uuid import uuid4

import pymupdf as pdf
import pytest
from playwright.sync_api import sync_playwright

ORIGIN = "http://localhost"


def auth():
    token = os.getenv("BADGERDOC_TOKEN")
    if not token and Path(".env").exists():
        # Don't pass the whole Compose environment to Chrome or its driver.
        with Path(".env").open() as settings:
            for line in settings:
                if line.startswith("BADGERDOC_TOKEN="):
                    token = line.partition("=")[2].strip().strip("\"'")
                    break
    if not token:
        pytest.fail("Configure BADGERDOC_TOKEN on the local test stack")
    return {"authorization": "Token " + token}


@pytest.fixture(scope="session")
def driver():
    with sync_playwright() as playwright:
        yield playwright


@pytest.fixture(scope="session")
def api(driver):
    request = driver.request.new_context(
        base_url=ORIGIN + "/badgerdoc/", extra_http_headers=auth()
    )
    try:
        assert request.get("user/me").ok, "Check local Django authentication"
        yield request
    finally:
        request.dispose()


@pytest.fixture(scope="session")
def browser(driver):
    instance = driver.chromium.launch(
        channel="chrome",
        headless=os.getenv("PDF_EDIT_HEADED") != "1",
        args=["--host-resolver-rules=MAP minio 127.0.0.1"],
    )
    yield instance
    instance.close()


@pytest.fixture
def workspace(browser):
    contexts = []
    headers = auth()

    def open_session():
        context = browser.new_context(
            base_url=ORIGIN, viewport={"width": 1600, "height": 1000}
        )
        contexts.append(context)
        # Keep the application credential off original/PNG storage requests.
        context.route(
            ORIGIN + "/badgerdoc/**",
            lambda route: route.continue_(
                headers={**route.request.headers, **headers}
            ),
        )
        return context.new_page()

    yield open_session
    for context in contexts:
        context.close()


@pytest.fixture
def upload(api):
    created = []

    def convert(data):
        with pdf.open(stream=data) as source:
            count = len(source)
        response = api.post(
            "document/",
            multipart={
                "extension": "pdf",
                "file": {
                    "name": f"pdf-edit-{uuid4().hex}.pdf",
                    "mimeType": "application/pdf",
                    "buffer": data,
                },
            },
        )
        assert response.status == 201
        key = response.json()["id"]
        created.append(key)
        # Do not mistake the known empty viewer before conversion for a
        # product failure. The layout-readiness test controls its own gap.
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            dzi = api.get(f"document/{key}/dzi/")
            assert dzi.ok
            if len(dzi.json()) == count:
                return key
            time.sleep(1)
        pytest.fail(f"Conversion did not produce {count} DZI pages for {key}")

    yield convert
    for key in created:
        result = api.delete(f"document/{key}/", timeout=120_000)
        assert result.status == 204, f"Could not remove test document {key}"
