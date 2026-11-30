import hashlib

import pytest

from documents.models import Document
from documents.serializers import DocumentSerializer


@pytest.fixture
def document(org_with_roles):
    org, users = org_with_roles

    return Document.objects.create(
        organization=org,
        uploaded_by=users["ADMIN"],
        title="Test PDF",
        original_filename="test.pdf",
        size_bytes=1024,
        sha256=hashlib.sha256(b"test").hexdigest(),
    )


def test_document_creation(document):
    assert document.status == "UPLOADED"
    assert document.content_type == "application/pdf"
    assert document.size_bytes == 1024
    assert document.extracted_data == {}
    assert document.ingestion_version == 1


def test_storage_key(document):
    document.original_filename = "../../unsafe.pdf"

    assert document.storage_key() == (
        f"orgs/{document.organization_id}/"
        f"documents/{document.id}/original.pdf"
    )


def test_successful_processing(document):
    document.transition("QUEUED")
    document.transition("PROCESSING")
    document.transition("READY")

    document.refresh_from_db()

    assert document.status == "READY"


def test_failed_processing(document):
    document.transition("QUEUED")
    document.transition("PROCESSING")
    document.transition("FAILED", error="Processing failed")

    document.refresh_from_db()

    assert document.status == "FAILED"
    assert document.error_message == "Processing failed"


def test_retry_failed_document(document):
    document.transition("FAILED", error="Upload failed")
    document.transition("QUEUED")

    document.refresh_from_db()

    assert document.status == "QUEUED"
    assert document.error_message == ""


def test_reprocess_ready_document(document):
    document.transition("QUEUED")
    document.transition("PROCESSING")
    document.transition("READY")
    document.transition("QUEUED")

    document.refresh_from_db()

    assert document.status == "QUEUED"


@pytest.mark.parametrize(
    "current, target",
    [
        ("UPLOADED", "READY"),
        ("UPLOADED", "PROCESSING"),
        ("QUEUED", "READY"),
        ("PROCESSING", "UPLOADED"),
        ("FAILED", "READY"),
        ("READY", "PROCESSING"),
    ],
)
def test_invalid_transition(document, current, target):
    document.status = current
    document.save(update_fields=["status"])

    with pytest.raises(ValueError):
        document.transition(target)

    document.refresh_from_db()

    assert document.status == current


def test_serializer_protected_fields():
    serializer = DocumentSerializer()

    assert serializer.fields["status"].read_only
    assert serializer.fields["sha256"].read_only
    assert serializer.fields["organization"].read_only

    assert "s3_key" not in serializer.fields
