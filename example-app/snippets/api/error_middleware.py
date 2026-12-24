from django.http import HttpRequest, JsonResponse
from django.utils.deprecation import MiddlewareMixin


class PoliPageErrorMiddleware(MiddlewareMixin):
    def process_exception(
        self, request: HttpRequest, exception: Exception
    ) -> JsonResponse | None: ...
