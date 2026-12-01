import hashlib
import logging

from django.core.files.storage import default_storage
from django.utils.text import get_valid_filename
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.mixins import OrgScopedMixin
from core.permissions import IsOrgMember, require_role

from .models import Document
from .serializers import DocumentSerializer
from .validators import validate_pdf


logger = logging.getLogger(__name__)


class DocumentListCreateView(
    OrgScopedMixin,
    generics.ListCreateAPIView,
):
    queryset = Document.objects.all()
    serializer_class = DocumentSerializer
    parser_classes = [MultiPartParser]

    def get_permissions(self):
        if self.request.method == "POST":
            return [
                IsAuthenticated(),
                require_role("MANAGER")(),
            ]

        return [
            IsAuthenticated(),
            IsOrgMember(),
        ]

    def create(self, request, org_id):
        file = request.FILES.get("file")

        validate_pdf(file)

        filename = get_valid_filename(file.name)[:255]

        title = request.data.get("title", "").strip()
        title = title or filename

        if len(title) > 255:
            raise ValidationError(
                {"title": "Title must not exceed 255 characters."}
            )

        sha = hashlib.sha256()

        for chunk in file.chunks():
            sha.update(chunk)

        file.seek(0)

        document = Document(
            organization_id=org_id,
            uploaded_by=request.user,
            title=title,
            original_filename=filename,
            content_type="application/pdf",
            size_bytes=file.size,
            sha256=sha.hexdigest(),
        )

        document.s3_key = default_storage.save(
            document.storage_key(),
            file,
        )

        try:
            document.save()
        except Exception:
            try:
                default_storage.delete(document.s3_key)
            except Exception:
                logger.exception(
                    "Failed to clean up document storage."
                )
            raise

        return Response(
            self.get_serializer(document).data,
            status=201,
        )
