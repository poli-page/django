"""Demo views — one per SDK step + the / demo page and its manifest.

One view per step of the nine-step demo contract in poli-page/django#2.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Literal, cast

from django.http import (
    FileResponse,
    HttpRequest,
    HttpResponse,
    JsonResponse,
    StreamingHttpResponse,
)
from poli_page import RenderInput, ThumbnailOptions
from poli_page.fs import render_to_file as sdk_render_to_file

from django_poli_page import client
from django_poli_page.http import (
    document_redirect_response,
    pdf_response,
    pdf_stream_response,
    preview_response,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
KIT_DIR = STATIC_DIR / "poli-demo"

DEFAULT_PROJECT = "getting-started"
DEFAULT_TEMPLATE = "welcome"
DEFAULT_NAME = "SDK Demo"

THUMBNAIL_WIDTH_RANGE = range(64, 1201)
THUMBNAIL_FORMATS = ("png", "jpeg", "webp")
DEFAULT_THUMBNAIL_WIDTH = 240


def _render_input(request: HttpRequest) -> RenderInput:
    """The SDK input from the optional `project`, `template` and `name` query parameters.

    A missing or blank parameter keeps its default.
    """
    query = request.GET
    return {
        "project": query.get("project") or DEFAULT_PROJECT,
        "template": query.get("template") or DEFAULT_TEMPLATE,
        "data": {"name": query.get("name") or DEFAULT_NAME},
    }


def dashboard(request: HttpRequest) -> FileResponse:
    """The shared Poli Page demo page (vendored in `static/poli-demo/`)."""
    return FileResponse((KIT_DIR / "index.html").open("rb"), content_type="text/html")


def demo_manifest(request: HttpRequest) -> FileResponse:
    """The manifest the demo page reads: its calls and, for each, the handler's code."""
    return FileResponse(
        (STATIC_DIR / "demo-manifest.json").open("rb"), content_type="application/json"
    )


# Step 1: render.pdf
def render_pdf(request: HttpRequest) -> HttpResponse:
    pdf = client.render.pdf(_render_input(request))
    return pdf_response(pdf, "welcome.pdf", as_attachment=False)


# Step 2: render.pdf_stream
# The SDK stream goes to the helper as is: the render and the download start in the
# view, so an SDK error reaches the error handler instead of a committed 200 PDF.
def render_stream(request: HttpRequest) -> StreamingHttpResponse:
    stream = client.render.pdf_stream(_render_input(request))
    return pdf_stream_response(stream, "welcome-streamed.pdf", as_attachment=False)


# Step 2b: render.preview
def render_preview(request: HttpRequest) -> HttpResponse:
    preview = client.render.preview(_render_input(request))
    return preview_response(preview)


# Step 3: render_to_file
def render_to_file(request: HttpRequest) -> JsonResponse:
    output = Path(__file__).resolve().parent.parent / "output" / "welcome.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)
    sdk_render_to_file(client, _render_input(request), output)
    return JsonResponse({"path": str(output), "size_bytes": output.stat().st_size})


# Step 4: render.document
def document_create(request: HttpRequest) -> JsonResponse:
    descriptor = client.render.document(_render_input(request))
    return JsonResponse(
        {
            "id": descriptor.document_id,
            "document_id": descriptor.document_id,
            "page_count": descriptor.page_count,
            "size_bytes": descriptor.size_bytes,
            "environment": descriptor.environment,
            "expires_at": descriptor.expires_at,
            "presigned_pdf_url": descriptor.presigned_pdf_url,
        }
    )


# Steps 5 + 8: documents.get (GET) + documents.delete (DELETE) share the URL.
def document_handle(request: HttpRequest, doc_id: str) -> HttpResponse:
    if request.method == "GET":
        descriptor = client.documents.get(doc_id)
        return document_redirect_response(descriptor)
    if request.method == "DELETE":
        client.documents.delete(doc_id)
        return HttpResponse(status=204)
    return HttpResponse(status=405)


def _error(message: str, status: int) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)


# Step 6: documents.thumbnails
def document_thumbnails(request: HttpRequest, doc_id: str) -> JsonResponse:
    width = request.GET.get("width") or str(DEFAULT_THUMBNAIL_WIDTH)
    image_format = request.GET.get("format")
    if not (width.isdecimal() and len(width) <= 4) or int(width) not in THUMBNAIL_WIDTH_RANGE:
        return _error(
            f"width must be an integer from {THUMBNAIL_WIDTH_RANGE.start} "
            f"to {THUMBNAIL_WIDTH_RANGE.stop - 1}",
            400,
        )
    if image_format and image_format not in THUMBNAIL_FORMATS:
        return _error(f"format must be one of {', '.join(THUMBNAIL_FORMATS)}", 400)
    options: ThumbnailOptions = {"width": int(width)}
    if image_format:
        options["format"] = cast(Literal["png", "jpeg", "webp"], image_format)
    thumbs = client.documents.thumbnails(doc_id, options)
    return JsonResponse(
        {
            "count": len(thumbs),
            "thumbnails": [
                {
                    "page": t.page,
                    "width": t.width,
                    "height": t.height,
                    "content_type": t.content_type,
                    "base64": t.data,
                    # The demo page reads these two keys.
                    "contentType": t.content_type,
                    "data": t.data,
                }
                for t in thumbs
            ],
        }
    )


# Step 7: documents.preview
def document_preview(request: HttpRequest, doc_id: str) -> HttpResponse:
    result = client.documents.preview(doc_id)
    return preview_response(result)


# Step 8b: documents.proof
def document_proof(request: HttpRequest, doc_id: str) -> JsonResponse:
    return JsonResponse(dataclasses.asdict(client.documents.proof(doc_id)))


# Step 8c: documents.verify, on the SHA-256 of the stored PDF: is it one the API issued?
def document_verify(request: HttpRequest, doc_id: str) -> JsonResponse:
    descriptor = client.documents.get(doc_id)
    if descriptor.sha256 is None:
        return _error("The API did not send a SHA-256 for this document.", 409)
    return JsonResponse(dataclasses.asdict(client.documents.verify(descriptor.sha256)))


# Step 8d: auth.whoami
def whoami(request: HttpRequest) -> JsonResponse:
    return JsonResponse(dataclasses.asdict(client.auth.whoami()))


# Step 9: deliberate 404 TEMPLATE_NOT_FOUND (getting-started has no such template).
# No try/except: the PoliPageError reaches django-poli-page's error handler, which
# answers 404 with the error's to_payload() body.
def error_not_found(request: HttpRequest) -> HttpResponse:
    pdf = client.render.pdf(
        {
            "project": "getting-started",
            "template": "does-not-exist",
            "data": {},
        }
    )
    return pdf_response(pdf, "does-not-exist.pdf", as_attachment=False)
