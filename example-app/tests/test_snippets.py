"""The code the docs show: `example-app/snippets/`.

Each snippet runs here, against the local mock API where it calls Poli Page. `README.md` links
to these files and the docs pages embed them, so none of those pages keeps a Python fence of
its own.
"""

from __future__ import annotations

import json
import re
import runpy
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from django.apps import apps
from django.http import HttpResponse, StreamingHttpResponse
from django.test import RequestFactory, override_settings
from mock_api import DESCRIPTOR, PDF, PDF_STEPS, TEST_API_KEY, mock_api
from snippets import error_views, quick_start_views, responses_views, tasks

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_PAGES = "docs/src/content/docs"
PAGES = [
    "README.md",
    f"{DOCS_PAGES}/concepts/client-access.mdx",
    f"{DOCS_PAGES}/concepts/configuration.mdx",
    f"{DOCS_PAGES}/concepts/responses.mdx",
    f"{DOCS_PAGES}/getting-started/install.mdx",
    f"{DOCS_PAGES}/getting-started/quick-start.mdx",
]
#: A link of the README, or a `?raw` import of a docs page, to a file of the example app.
EXAMPLE_APP_FILE = re.compile(
    r"(?:https://github\.com/poli-page/django/blob/main/example-app|@example-app)/([\w./-]+\.py)"
)


@pytest.mark.parametrize("page", PAGES)
def test_page_shows_snippet_files_instead_of_python_fences(page: str) -> None:
    text = (REPO_ROOT / page).read_text(encoding="utf-8")

    assert re.findall(r"^\s*(?:```|~~~)\s*(?:py|python|python3|pycon)\b", text, re.M) == []
    files = EXAMPLE_APP_FILE.findall(text)
    assert files, "no file of the example app is shown"
    assert [name for name in files if not (REPO_ROOT / "example-app" / name).is_file()] == []


@pytest.mark.parametrize(
    "module", ["install_settings", "configuration_settings", "error_handler_settings"]
)
def test_settings_snippet_passes_the_app_validation(
    module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("POLI_PAGE_API_KEY", TEST_API_KEY)
    snippet = runpy.run_module(f"snippets.{module}")

    with (
        override_settings(POLI_PAGE=snippet["POLI_PAGE"], MIDDLEWARE=[]),
        warnings.catch_warnings(),
    ):
        warnings.simplefilter("error")  # an unknown key only warns
        apps.get_app_config("django_poli_page").ready()


_INVOICE = {"project": "billing", "template": "invoice", "data": {"invoiceNumber": "INV-001"}}
_NOT_FOUND = {"status": 404, "json": {"code": "NOT_FOUND", "message": "No such template."}}
_PREVIEW = {"status": 200, "json": {"html": "<h1>Invoice</h1>"}}


@pytest.mark.parametrize(
    ("view", "argument", "responses", "status", "header"),
    [
        (
            quick_start_views.invoice_view,
            "INV-001",
            PDF_STEPS,
            200,
            ("Content-Disposition", 'attachment; filename="invoice-INV-001.pdf"'),
        ),
        (
            error_views.invoice_view,
            "INV-001",
            [_NOT_FOUND, *PDF_STEPS],
            200,
            ("Content-Disposition", 'attachment; filename="invoice-INV-001.pdf"'),
        ),
        (
            responses_views.invoice_pdf,
            "INV-001",
            PDF_STEPS,
            200,
            ("Content-Disposition", 'inline; filename="invoice-INV-001.pdf"'),
        ),
        (
            responses_views.document_preview,
            "doc_abc123",
            [_PREVIEW],
            200,
            ("Content-Type", "text/html; charset=utf-8"),
        ),
        (
            responses_views.document_download,
            "doc_abc123",
            [{"status": 200, "json": {**DESCRIPTOR, "presignedPdfUrl": "https://s3.test/a.pdf"}}],
            302,
            ("Location", "https://s3.test/a.pdf"),
        ),
    ],
)
def test_view_snippet_answers(
    view: Callable[[Any, str], HttpResponse | StreamingHttpResponse],
    argument: str,
    responses: list[dict[str, Any]],
    status: int,
    header: tuple[str, str],
) -> None:
    with mock_api(responses) as server:
        response = view(RequestFactory().get("/"), argument)
        if isinstance(response, StreamingHttpResponse):
            assert response.getvalue() == PDF
        response.close()

    name, value = header
    assert (response.status_code, response[name]) == (status, value)
    assert len(server.requests) == len(responses)


def test_task_snippet_writes_the_rendered_pdf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tasks, "Path", lambda _: tmp_path)  # it writes under /var/invoices

    with mock_api(PDF_STEPS) as server:
        written = tasks.archive_invoice("INV-001")

    assert written == tmp_path / "INV-001.pdf"
    assert written.read_bytes() == PDF
    assert json.loads(server.requests[0].body) == _INVOICE
