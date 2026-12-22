from django.urls import path, re_path
from django.views.static import serve

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("demo-manifest.json", views.demo_manifest, name="demo_manifest"),
    re_path(
        r"^poli-demo/(?P<path>.+)$",
        serve,
        {"document_root": views.KIT_DIR},
        name="poli_demo",
    ),
    # Render endpoints
    path("render/pdf", views.render_pdf, name="render_pdf"),
    path("render/stream", views.render_stream, name="render_stream"),
    path("render/preview", views.render_preview, name="render_preview"),
    path("render/file", views.render_to_file, name="render_to_file"),
    # Document endpoints
    path("documents", views.document_create, name="document_create"),
    path("documents/<str:doc_id>", views.document_handle, name="document_handle"),
    path(
        "documents/<str:doc_id>/thumbnails",
        views.document_thumbnails,
        name="document_thumbnails",
    ),
    path("documents/<str:doc_id>/preview", views.document_preview, name="document_preview"),
    path("documents/<str:doc_id>/proof", views.document_proof, name="document_proof"),
    path("documents/<str:doc_id>/verify", views.document_verify, name="document_verify"),
    path("me", views.whoami, name="whoami"),
    # Error handling
    path("errors/not-found", views.error_not_found, name="error_not_found"),
]
