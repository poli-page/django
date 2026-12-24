# urls.py
from django.urls import path

from snippets.quick_start_views import invoice_view

urlpatterns = [
    path("invoices/<str:invoice_id>/", invoice_view),
]
