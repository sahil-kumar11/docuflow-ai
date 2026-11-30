import uuid

from django.conf import settings
from django.db import models


class Document(models.Model):

    class Status(models.TextChoices):
        UPLOADED = "UPLOADED", "Uploaded"
        QUEUED = "QUEUED", "Queued"
        PROCESSING = "PROCESSING", "Processing"
        READY = "READY", "Ready"
        FAILED = "FAILED", "Failed"

    ALLOWED = {
        "UPLOADED": {"QUEUED", "FAILED"},
        "QUEUED": {"PROCESSING", "FAILED"},
        "PROCESSING": {"READY", "FAILED"},
        "READY": {"QUEUED"},
        "FAILED": {"QUEUED"},
    }

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="documents",
    )

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
    )

    title = models.CharField(max_length=255)
    original_filename = models.CharField(max_length=255)

    content_type = models.CharField(
        max_length=100,
        default="application/pdf",
    )

    size_bytes = models.BigIntegerField()

    sha256 = models.CharField(
        max_length=64,
        db_index=True,
    )

    s3_key = models.CharField(
        max_length=500,
        blank=True,
    )

    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.UPLOADED,
    )

    page_count = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    error_message = models.TextField(blank=True)

    extracted_data = models.JSONField(
        default=dict,
        blank=True,
    )

    ingestion_version = models.PositiveIntegerField(default=1)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "-created_at"]),
        ]

    def __str__(self):
        return self.title

    def storage_key(self):
        return (
            f"orgs/{self.organization_id}/"
            f"documents/{self.id}/original.pdf"
        )

    def transition(self, new, error=""):
        if new not in self.ALLOWED.get(self.status, set()):
            raise ValueError(
                f"{self.status} -> {new} is not allowed"
            )

        self.status = new
        self.error_message = error

        self.save(
            update_fields=[
                "status",
                "error_message",
                "updated_at",
            ]
        )
