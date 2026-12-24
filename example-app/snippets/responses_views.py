# views.py
from django.http import HttpRequest, HttpResponse, StreamingHttpResponse

from django_poli_page import client
from django_poli_page.http import (
    document_redirect_response,
    pdf_stream_response,
    preview_response,
)


def invoice_pdf(request: HttpRequest, invoice_id: str) -> StreamingHttpResponse:
    stream = client.render.pdf_stream(
        {
            "project": "billing",
            "template": "invoice",
            "data": {"invoiceNumber": invoice_id},
        }
    )
    return pdf_stream_response(stream, f"invoice-{invoice_id}.pdf", as_attachment=False)


def document_preview(request: HttpRequest, document_id: str) -> HttpResponse:
    return preview_response(client.documents.preview(document_id))


def document_download(request: HttpRequest, document_id: str) -> HttpResponse:
    return document_redirect_response(client.documents.get(document_id))
