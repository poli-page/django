from django.http import HttpResponse


def pdf_response(
    pdf: bytes, filename: str = "document.pdf", *, as_attachment: bool = True
) -> HttpResponse: ...
