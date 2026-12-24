from django.http import HttpResponse
from poli_page import DocumentPreviewResult


def preview_response(preview: DocumentPreviewResult) -> HttpResponse: ...
