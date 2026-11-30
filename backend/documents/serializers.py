from rest_framework import serializers

from .models import Document


class DocumentSerializer(serializers.ModelSerializer):

    class Meta:
        model = Document

        fields = (
            "id",
            "organization",
            "uploaded_by",
            "title",
            "original_filename",
            "content_type",
            "size_bytes",
            "sha256",
            "status",
            "page_count",
            "error_message",
            "ingestion_version",
            "created_at",
            "updated_at",
        )

        read_only_fields = fields
