from django.http import HttpResponsePermanentRedirect, HttpResponseRedirect
from poli_page import DocumentDescriptor


def document_redirect_response(
    descriptor: DocumentDescriptor, *, permanent: bool = False
) -> HttpResponseRedirect | HttpResponsePermanentRedirect: ...
