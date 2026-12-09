"""The demo routes read `project`, `template` and `name` (and the thumbnails `width`/`format`)
from the query; a call without parameters keeps the default input."""

from __future__ import annotations

import base64
import json
from collections.abc import Mapping, Sequence
from typing import Any

import pytest
from django.conf import settings
from django.test import Client, override_settings
from mock_api import MockServer

TEST_API_KEY = "pp_sandbox_0123456789abcdef0123456789abcdef"
PDF = b"%PDF-1.4\n%%EOF\n"

DESCRIPTOR: dict[str, Any] = {
    "apiKeyId": None,
    "createdAt": "2026-09-29T09:45:22.000Z",
    "diagnostics": [],
    "documentId": "doc_abc123",
    "environment": "sandbox",
    "expiresAt": "2026-09-29T10:00:22.000Z",
    "format": "A4",
    "locale": None,
    "metadata": {},
    "organizationId": "org_xyz",
    "orientation": "portrait",
    "pageCount": 1,
    "presignedPdfUrl": "{{mock}}/storage/doc_abc123.pdf",
    "projectId": None,
    "projectSlug": "getting-started",
    "sizeBytes": len(PDF),
    "templateId": None,
    "templateSlug": "welcome",
}

PDF_STEPS: list[dict[str, Any]] = [
    {"status": 200, "json": DESCRIPTOR},
    {
        "status": 200,
        "headers": {"content-type": "application/pdf"},
        "base64": base64.b64encode(PDF).decode(),
    },
]

DEFAULT_INPUT = {"project": "getting-started", "template": "welcome", "data": {"name": "SDK Demo"}}


def _call(method: str, url: str, responses: Sequence[Mapping[str, Any]]) -> tuple[Any, MockServer]:
    server = MockServer(responses)
    try:
        poli_page = {**settings.POLI_PAGE, "API_KEY": TEST_API_KEY, "BASE_URL": server.origin}
        with override_settings(POLI_PAGE=poli_page):
            client = Client(raise_request_exception=False)
            response = client.generic(method, url)
            if response.streaming:
                response.getvalue()  # drain a streamed answer
            response.close()
    finally:
        server.close()
    return response, server


def _sent(server: MockServer) -> dict[str, Any]:
    """The JSON body of the first request the SDK sent to the API."""
    return json.loads(server.requests[0].body)


@pytest.mark.parametrize(
    ("method", "path", "responses"),
    [
        ("GET", "/render/pdf", PDF_STEPS),
        ("GET", "/render/stream", PDF_STEPS),
        ("POST", "/render/file", PDF_STEPS),
        ("POST", "/documents", [{"status": 200, "json": DESCRIPTOR}]),
    ],
)
class TestRenderRoutes:
    def test_no_parameter_keeps_the_default_input(
        self, method: str, path: str, responses: list[dict[str, Any]]
    ) -> None:
        _, server = _call(method, path, responses)

        assert _sent(server) == DEFAULT_INPUT

    def test_query_overrides_project_template_and_name(
        self, method: str, path: str, responses: list[dict[str, Any]]
    ) -> None:
        _, server = _call(method, f"{path}?project=acme&template=invoice&name=Ada", responses)

        assert _sent(server) == {
            "project": "acme",
            "template": "invoice",
            "data": {"name": "Ada"},
        }


def test_name_alone_reaches_the_sdk_as_data_name() -> None:
    _, server = _call("GET", "/render/pdf?name=Ada", PDF_STEPS)

    assert _sent(server) == {**DEFAULT_INPUT, "data": {"name": "Ada"}}


def test_unknown_template_answers_the_template_not_found_payload() -> None:
    response, server = _call(
        "GET",
        "/render/pdf?template=does-not-exist",
        [
            {
                "status": 404,
                "headers": {"x-request-id": "req_demo_404"},
                "json": {
                    "error": "TEMPLATE_NOT_FOUND",
                    "detail": "Template 'does-not-exist' not found in project 'getting-started'.",
                    "requestId": "req_demo_404",
                },
            }
        ],
    )

    assert _sent(server)["template"] == "does-not-exist"
    assert response.status_code == 404
    assert json.loads(response.content) == {
        "code": "TEMPLATE_NOT_FOUND",
        "message": "Template 'does-not-exist' not found in project 'getting-started'.",
        "status": 404,
        "requestId": "req_demo_404",
    }


THUMBNAILS: dict[str, Any] = {
    "thumbnails": [
        {"page": 1, "width": 100, "height": 140, "contentType": "image/webp", "data": "AAAA"}
    ]
}


@pytest.mark.parametrize(
    ("query", "sent"),
    [
        ("", {"thumbnails": {"width": 240}}),
        ("?width=100", {"thumbnails": {"width": 100}}),
        ("?format=webp", {"thumbnails": {"width": 240, "format": "webp"}}),
        ("?width=64&format=png", {"thumbnails": {"width": 64, "format": "png"}}),
        ("?width=1200&format=jpeg", {"thumbnails": {"width": 1200, "format": "jpeg"}}),
    ],
)
def test_thumbnails_pass_width_and_format_to_the_sdk(query: str, sent: dict[str, Any]) -> None:
    response, server = _call(
        "GET", f"/documents/doc_abc123/thumbnails{query}", [{"status": 200, "json": THUMBNAILS}]
    )

    assert response.status_code == 200
    assert server.requests[0].path == "/v1/documents/doc_abc123/thumbnails"
    assert _sent(server) == sent
    assert json.loads(response.content)["thumbnails"][0]["width"] == 100


@pytest.mark.parametrize(
    "query",
    ["?width=63", "?width=1201", "?width=abc", "?width=-80", "?format=gif"],
)
def test_thumbnails_reject_an_invalid_width_or_format(query: str) -> None:
    response, server = _call("GET", f"/documents/doc_abc123/thumbnails{query}", [])

    assert response.status_code == 400
    assert response["Content-Type"] == "application/json"
    assert "error" in json.loads(response.content)
    assert server.requests == []
