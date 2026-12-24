from collections.abc import Iterable, Iterator
from contextlib import AbstractContextManager

from django.http import StreamingHttpResponse


def pdf_stream_response(
    chunks: AbstractContextManager[Iterator[bytes]] | Iterable[bytes],
    filename: str = "document.pdf",
    *,
    as_attachment: bool = True,
) -> StreamingHttpResponse: ...
