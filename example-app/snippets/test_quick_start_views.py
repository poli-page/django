# test_views.py
from unittest import mock

import pytest
from django.test import Client
from poli_page import NotFoundError


@pytest.mark.urls("snippets.quick_start_urls")
def test_invoice_pdf() -> None:
    with mock.patch("snippets.quick_start_views.client") as fake:
        fake.render.pdf.return_value = b"%PDF-1.7"
        response = Client().get("/invoices/INV-001/")

    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response["Content-Disposition"] == 'attachment; filename="invoice-INV-001.pdf"'
    fake.render.pdf.assert_called_once_with(
        {
            "project": "billing",
            "template": "invoice",
            "data": {"invoiceNumber": "INV-001"},
        }
    )


@pytest.mark.urls("snippets.quick_start_urls")
def test_missing_template_is_a_404_json() -> None:
    error = NotFoundError(
        "Template 'invoice' not found in project 'billing'.",
        code="TEMPLATE_NOT_FOUND",
        status=404,
        request_id="req_123",
    )
    with mock.patch("snippets.quick_start_views.client") as fake:
        fake.render.pdf.side_effect = error
        response = Client().get("/invoices/INV-001/")

    assert response.status_code == 404
    assert response.json() == {
        "code": "TEMPLATE_NOT_FOUND",
        "message": "Template 'invoice' not found in project 'billing'.",
        "status": 404,
        "requestId": "req_123",
    }
