"""The code the docs show: `example-app/snippets/`.

Each snippet runs here, against the local mock API where it calls Poli Page; the declarations
of `snippets/api/` are compared with the package's. The snippet that is itself a test,
`snippets/test_quick_start_views.py`, pytest runs as one. `README.md` links to these files and
the docs pages embed them, so none of those pages keeps a Python fence of its own.
"""

from __future__ import annotations

import inspect
import json
import logging
import re
import runpy
import tomllib
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from django.apps import apps
from django.conf import settings
from django.dispatch import Signal
from django.http import HttpResponse, StreamingHttpResponse
from django.test import RequestFactory, override_settings
from mock_api import DESCRIPTOR, PDF, PDF_STEPS, TEST_API_KEY, mock_api
from poli_page import NotFoundError, PoliPage
from snippets import error_views, quick_start_views, responses_views, signal_receivers, tasks

import django_poli_page
from django_poli_page import _client, http, middleware, signals

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_PAGES = "docs/src/content/docs"
PAGES = [
    "README.md",
    f"{DOCS_PAGES}/concepts/client-access.mdx",
    f"{DOCS_PAGES}/concepts/configuration.mdx",
    f"{DOCS_PAGES}/concepts/responses.mdx",
    f"{DOCS_PAGES}/getting-started/install.mdx",
    f"{DOCS_PAGES}/getting-started/quick-start.mdx",
    f"{DOCS_PAGES}/production/errors.mdx",
    f"{DOCS_PAGES}/production/observability.mdx",
    f"{DOCS_PAGES}/production/testing.mdx",
    f"{DOCS_PAGES}/reference/api.mdx",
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


def test_pypi_readme_links_to_the_release_tag() -> None:
    """A PyPI page cannot change after the upload, so its links must not follow main."""
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    hook = pyproject["tool"]["hatch"]["metadata"]["hooks"]["fancy-pypi-readme"]
    assert hook["fragments"] == [{"path": "README.md"}]
    published = readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    for substitution in hook["substitutions"]:
        published = re.sub(substitution["pattern"], substitution["replacement"], published)

    on_main = "github.com/poli-page/django/blob/main/example-app/"
    on_tag = "github.com/poli-page/django/blob/v$HFPR_VERSION/example-app/"
    assert on_main not in published
    assert published.count(on_tag) == readme.count(on_main) > 0


@pytest.mark.parametrize(
    ("module", "installed_apps", "adds_error_handler"),
    [
        ("install_settings", ["django_poli_page"], True),
        ("configuration_settings", None, True),
        ("error_handler_settings", None, False),
    ],
)
def test_settings_snippet_configures_the_app(
    module: str,
    installed_apps: list[str] | None,
    adds_error_handler: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("POLI_PAGE_API_KEY", TEST_API_KEY)
    snippet = runpy.run_module(f"snippets.{module}")

    with (
        override_settings(POLI_PAGE=snippet["POLI_PAGE"], MIDDLEWARE=[]),
        warnings.catch_warnings(),
    ):
        warnings.simplefilter("error")  # an unknown key only warns
        apps.get_app_config("django_poli_page").ready()
        assert bool(settings.MIDDLEWARE) is adds_error_handler

    assert snippet.get("INSTALLED_APPS") == installed_apps


_INVOICE = {"project": "billing", "template": "invoice", "data": {"invoiceNumber": "INV-001"}}
_NOT_FOUND = {"status": 404, "json": {"code": "NOT_FOUND", "message": "No such template."}}
_PREVIEW = {
    "status": 200,
    "headers": {"content-type": "text/html", "x-document-page-count": "1"},
    "text": "<h1>Invoice</h1>",
}


_FALLBACK = {"project": "billing", "template": "fallback", "data": {}}
_STORED = "/storage/doc_abc123.pdf"  # where the descriptor's PDF is downloaded from


@pytest.mark.parametrize(
    ("view", "argument", "responses", "sent", "status", "header", "body"),
    [
        (
            quick_start_views.invoice_view,
            "INV-001",
            PDF_STEPS,
            [_INVOICE, _STORED],
            200,
            ("Content-Disposition", 'attachment; filename="invoice-INV-001.pdf"'),
            PDF,
        ),
        (
            error_views.invoice_view,
            "INV-001",
            [_NOT_FOUND, *PDF_STEPS],
            [_INVOICE, _FALLBACK, _STORED],
            200,
            ("Content-Disposition", 'attachment; filename="invoice-INV-001.pdf"'),
            PDF,
        ),
        (
            responses_views.invoice_pdf,
            "INV-001",
            PDF_STEPS,
            [_INVOICE, _STORED],
            200,
            ("Content-Disposition", 'inline; filename="invoice-INV-001.pdf"'),
            PDF,
        ),
        (
            responses_views.document_preview,
            "doc_abc123",
            [_PREVIEW],
            ["/v1/documents/doc_abc123/preview"],
            200,
            ("Content-Type", "text/html; charset=utf-8"),
            b"<h1>Invoice</h1>",
        ),
        (
            responses_views.document_download,
            "doc_abc123",
            [{"status": 200, "json": {**DESCRIPTOR, "presignedPdfUrl": "https://s3.test/a.pdf"}}],
            ["/v1/documents/doc_abc123"],
            302,
            ("Location", "https://s3.test/a.pdf"),
            b"",
        ),
    ],
)
def test_view_snippet_answers(
    view: Callable[[Any, str], HttpResponse | StreamingHttpResponse],
    argument: str,
    responses: list[dict[str, Any]],
    sent: list[dict[str, Any] | str],
    status: int,
    header: tuple[str, str],
    body: bytes,
) -> None:
    with mock_api(responses) as server:
        response = view(RequestFactory().get("/"), argument)
        answered = response.getvalue()  # joins streaming_content for a streamed answer
        response.close()

    name, value = header
    assert (response.status_code, response[name], answered) == (status, value, body)
    # A request with a body shows its input, one without shows its path.
    assert [json.loads(r.body) if r.body else r.path for r in server.requests] == sent


def test_task_snippet_writes_the_rendered_pdf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tasks, "Path", lambda _: tmp_path)  # it writes under /var/invoices

    with mock_api(PDF_STEPS) as server:
        written = tasks.archive_invoice("INV-001")

    assert written == tmp_path / "INV-001.pdf"
    assert written.read_bytes() == PDF
    assert json.loads(server.requests[0].body) == _INVOICE


def test_signal_snippet_logs_a_retry_and_the_failure(caplog: pytest.LogCaptureFixture) -> None:
    unavailable = {"status": 500, "json": {"code": "INTERNAL_ERROR", "message": "Try again."}}
    not_found = {**_NOT_FOUND, "headers": {"x-request-id": "req_123"}}
    no_delay = {**settings.POLI_PAGE, "RETRIES": {"DELAY_SECONDS": 0}}

    with (
        override_settings(POLI_PAGE=no_delay),
        mock_api([unavailable, not_found]),
        pytest.raises(NotFoundError),
    ):
        quick_start_views.invoice_view(RequestFactory().get("/"), "INV-001")

    # The SDK logs to the `poli_page` logger too: keep the receivers' own records.
    logged = [
        (r.levelno, r.getMessage())
        for r in caplog.records
        if r.pathname == signal_receivers.__file__
    ]
    assert logged == [
        (logging.WARNING, "retry 2 in 0.0ms: INTERNAL_ERROR"),
        (logging.ERROR, "NOT_FOUND request_id=req_123: No such template."),
    ]


def _api_snippet(name: str) -> dict[str, Any]:
    """The names a file of `snippets/api/`, the declarations of the API page, defines."""
    return runpy.run_path(str(REPO_ROOT / "example-app" / "snippets" / "api" / f"{name}.py"))


def _signature(function: Callable[..., Any]) -> inspect.Signature:
    return inspect.signature(function, eval_str=True)


@pytest.mark.parametrize(
    "function",
    [
        http.pdf_response,
        http.pdf_stream_response,
        http.preview_response,
        http.document_redirect_response,
    ],
)
def test_api_snippet_declares_the_helper_signature(function: Callable[..., Any]) -> None:
    declared = _api_snippet(function.__name__)[function.__name__]

    assert _signature(declared) == _signature(function)


def test_api_snippet_declares_the_error_middleware() -> None:
    declared = _api_snippet("error_middleware")["PoliPageErrorMiddleware"]
    real = middleware.PoliPageErrorMiddleware

    assert declared.__bases__ == real.__bases__
    assert _signature(declared.process_exception) == _signature(real.process_exception)


def test_api_snippet_declares_the_client() -> None:
    declared = _api_snippet("client")

    assert declared["client"] is django_poli_page.client
    assert declared["__annotations__"] == {"client": PoliPage}
    assert inspect.get_annotations(_client, eval_str=True)["client"] is PoliPage


def test_api_snippet_declares_every_signal() -> None:
    declared = _api_snippet("signals")["__annotations__"]

    assert declared == {
        name: Signal for name, value in vars(signals).items() if isinstance(value, Signal)
    }
