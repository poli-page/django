# invoices/tasks.py
from pathlib import Path

from poli_page.fs import render_to_file

from django_poli_page import client


def archive_invoice(invoice_number: str) -> Path:
    path = Path("/var/invoices") / f"{invoice_number}.pdf"
    render_to_file(
        client,
        {
            "project": "billing",
            "template": "invoice",
            "data": {"invoiceNumber": invoice_number},
        },
        path,
    )
    return path
