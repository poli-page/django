"""The demo routes read `project`, `template` and `name` (and the thumbnails `width`/`format`)
from the query; a call without parameters keeps the default input.

`/` answers the vendored `poli-demo/` page, `/demo-manifest.json` the manifest it reads: each
manifest `code` is the handler's own source, `version` the locked SDK version, and the vendored
files match their stamp.
"""

from __future__ import annotations

import base64
import hashlib
import inspect
import json
import re
import tomllib
from pathlib import Path
from typing import Any

import pytest
from django.test import Client
from django.urls import resolve
from mock_api import DESCRIPTOR, PDF, MockServer, request_django

PDF_STEPS: list[dict[str, Any]] = [
    {"status": 200, "json": DESCRIPTOR},
    {
        "status": 200,
        "headers": {"content-type": "application/pdf"},
        "base64": base64.b64encode(PDF).decode(),
    },
]

DEFAULT_INPUT = {"project": "getting-started", "template": "welcome", "data": {"name": "SDK Demo"}}


def _sent(server: MockServer) -> dict[str, Any]:
    """The JSON body of the first request the SDK sent to the API."""
    body: dict[str, Any] = json.loads(server.requests[0].body)
    return body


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
        _, _, server = request_django(method, path, responses)

        assert _sent(server) == DEFAULT_INPUT

    def test_query_overrides_project_template_and_name(
        self, method: str, path: str, responses: list[dict[str, Any]]
    ) -> None:
        _, _, server = request_django(
            method, f"{path}?project=acme&template=invoice&name=Ada", responses
        )

        assert _sent(server) == {
            "project": "acme",
            "template": "invoice",
            "data": {"name": "Ada"},
        }


def test_blank_parameters_keep_the_default_input() -> None:
    _, _, server = request_django("GET", "/render/pdf?project=&template=&name=", PDF_STEPS)

    assert _sent(server) == DEFAULT_INPUT


def test_name_alone_reaches_the_sdk_as_data_name() -> None:
    _, _, server = request_django("GET", "/render/pdf?name=Ada", PDF_STEPS)

    assert _sent(server) == {**DEFAULT_INPUT, "data": {"name": "Ada"}}


def test_unknown_template_answers_the_template_not_found_payload() -> None:
    response, body, server = request_django(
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
    assert json.loads(body) == {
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
        ("?width=", {"thumbnails": {"width": 240}}),
        ("?width=100&format=", {"thumbnails": {"width": 100}}),
    ],
)
def test_thumbnails_pass_width_and_format_to_the_sdk(query: str, sent: dict[str, Any]) -> None:
    response, body, server = request_django(
        "GET", f"/documents/doc_abc123/thumbnails{query}", [{"status": 200, "json": THUMBNAILS}]
    )

    assert response.status_code == 200
    assert server.requests[0].path == "/v1/documents/doc_abc123/thumbnails"
    assert _sent(server) == sent
    assert json.loads(body)["thumbnails"][0]["width"] == 100


@pytest.mark.parametrize(
    "query",
    ["?width=63", "?width=1201", "?width=abc", "?width=-80", "?format=gif", "?width=" + "1" * 4301],
)
def test_thumbnails_reject_an_invalid_width_or_format(query: str) -> None:
    response, body, server = request_django("GET", f"/documents/doc_abc123/thumbnails{query}", [])

    assert response.status_code == 400
    assert response["Content-Type"] == "application/json"
    assert "error" in json.loads(body)
    assert server.requests == []


APP_DIR = Path(__file__).resolve().parent.parent
KIT_DIR = APP_DIR / "demo" / "static" / "poli-demo"
MANIFEST_FILE = APP_DIR / "demo" / "static" / "demo-manifest.json"
CALLS = json.loads(MANIFEST_FILE.read_text())["calls"]


def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _body(response: Any) -> bytes:
    return b"".join(response.streaming_content) if response.streaming else bytes(response.content)


def _manifest() -> dict[str, Any]:
    manifest: dict[str, Any] = json.loads(_body(Client().get("/demo-manifest.json")))
    return manifest


def test_root_answers_the_kit_page() -> None:
    response = Client().get("/")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/html")
    assert _body(response) == (KIT_DIR / "index.html").read_bytes()


def test_kit_assets_are_served_under_poli_demo() -> None:
    response = Client().get("/poli-demo/demo.js")

    assert response.status_code == 200
    assert _body(response) == (KIT_DIR / "demo.js").read_bytes()


def test_manifest_answers_json_with_the_django_header() -> None:
    response = Client().get("/demo-manifest.json")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/json")
    manifest = json.loads(_body(response))
    assert manifest["framework"] == "Django"
    assert manifest["package"] == "poli-page"
    assert manifest["docs"] == "https://poli-page.github.io/django/"


def test_manifest_version_is_the_locked_package_version() -> None:
    lock = tomllib.loads((APP_DIR / "uv.lock").read_text())
    locked = next(p["version"] for p in lock["package"] if p["name"] == "poli-page")

    assert _manifest()["version"] == locked


def test_manifest_lists_one_call_per_route() -> None:
    calls = _manifest()["calls"]

    assert [(c["group"], c["label"]) for c in calls] == [
        ("Render", "PDF"),
        ("Render", "Stream"),
        ("Render", "File"),
        ("Documents", "Store"),
        ("Documents", "Get"),
        ("Documents", "Preview"),
        ("Documents", "Thumbnails"),
        ("Documents", "Delete"),
        ("Errors", "Not found"),
    ]


def test_manifest_flags_drive_the_stored_document_calls() -> None:
    calls = {c["id"]: c for c in _manifest()["calls"]}

    assert [i for i, c in calls.items() if c.get("storesDocument")] == ["document-store"]
    assert [i for i, c in calls.items() if c.get("deletesDocument")] == ["document-delete"]
    assert {i for i, c in calls.items() if c.get("needsDocument")} == {
        "document-get",
        "document-preview",
        "document-thumbnails",
        "document-delete",
    }


def _handler_source(call: dict[str, Any]) -> str:
    """The source of the view that answers the call's route."""
    path = call["route"].replace("{id}", "doc_abc123")
    return inspect.getsource(resolve(path).func)


@pytest.mark.parametrize("call", CALLS, ids=lambda c: c["id"])
def test_manifest_code_is_verbatim_in_its_handler(call: dict[str, Any]) -> None:
    assert _normalized(call["code"]) in _normalized(_handler_source(call))


@pytest.mark.parametrize("call", CALLS, ids=lambda c: c["id"])
def test_manifest_route_is_a_route_of_the_app(call: dict[str, Any]) -> None:
    path = call["route"].replace("{id}", "doc_abc123")

    assert resolve(path).route.replace("<str:doc_id>", "{id}") == call["route"].lstrip("/")


def test_kit_files_match_their_stamp() -> None:
    stamp = json.loads((KIT_DIR / "STAMP.json").read_text())

    assert stamp["files"]
    for name, sha256 in stamp["files"].items():
        assert hashlib.sha256((KIT_DIR / name).read_bytes()).hexdigest() == sha256, name


def test_store_answers_the_id_key_the_page_reads() -> None:
    _, body, _ = request_django("POST", "/documents", [{"status": 200, "json": DESCRIPTOR}])

    assert json.loads(body)["id"] == "doc_abc123"


def test_thumbnails_answer_the_keys_the_page_reads() -> None:
    _, body, _ = request_django(
        "GET", "/documents/doc_abc123/thumbnails", [{"status": 200, "json": THUMBNAILS}]
    )

    thumbnail = json.loads(body)["thumbnails"][0]
    assert thumbnail["data"] == thumbnail["base64"] == "AAAA"
    assert thumbnail["contentType"] == thumbnail["content_type"] == "image/webp"
