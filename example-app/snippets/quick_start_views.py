# views.py
from django.http import HttpRequest, HttpResponse

from django_poli_page import client
from django_poli_page.http import pdf_response


def invoice_view(request: HttpRequest, invoice_id: str) -> HttpResponse:
    pdf = client.render.pdf(
        {
            "project": "billing",
            "template": "invoice",
            "data": {"invoiceNumber": invoice_id},
        }
    )
    return pdf_response(pdf, f"invoice-{invoice_id}.pdf")
