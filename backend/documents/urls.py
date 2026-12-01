from django.urls import path

from .views import DocumentListCreateView


urlpatterns = [
    path(
        "<uuid:org_id>/documents/",
        DocumentListCreateView.as_view(),
        name="document-list",
    ),
]
