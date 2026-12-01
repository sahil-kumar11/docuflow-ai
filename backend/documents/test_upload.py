import hashlib
from pathlib import Path

import pytest
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from documents.models import Document


PDF_BYTES = (
    Path(__file__).resolve().parents[1]
    / "tests"
    / "fixtures"
    / "sample.pdf"
).read_bytes()


@pytest.fixture(autouse=True)
def isolated_storage(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {
            "BACKEND": (
                "django.core.files.storage.FileSystemStorage"
            ),
        },
    }


def pdf_file():
    return SimpleUploadedFile(
        "sample.pdf",
        PDF_BYTES,
        content_type="application/pdf",
    )


@pytest.mark.parametrize("role", ["ADMIN", "MANAGER"])
def test_valid_pdf_upload(org_with_roles, client_for, role):
    org, users = org_with_roles

    response = client_for(users[role]).post(
        reverse("document-list", kwargs={"org_id": org.id}),
        {
            "file": pdf_file(),
            "title": "Test Document",
        },
        format="multipart",
    )

    assert response.status_code == 201

    document = Document.objects.get(id=response.data["id"])

    assert document.organization == org
    assert document.uploaded_by == users[role]
    assert document.status == "UPLOADED"
    assert document.title == "Test Document"
    assert document.size_bytes == len(PDF_BYTES)

    assert document.sha256 == hashlib.sha256(
        PDF_BYTES
    ).hexdigest()

    assert document.s3_key == document.storage_key()

    with default_storage.open(document.s3_key, "rb") as saved:
        assert saved.read() == PDF_BYTES


@pytest.mark.parametrize(
    "filename, content",
    [
        ("fake.pdf", b"This is not a PDF"),
        ("sample.txt", PDF_BYTES),
    ],
)
def test_invalid_pdf_rejected(
    org_with_roles, client_for, filename, content
):
    org, users = org_with_roles

    file = SimpleUploadedFile(filename, content)

    response = client_for(users["ADMIN"]).post(
        reverse("document-list", kwargs={"org_id": org.id}),
        {"file": file},
        format="multipart",
    )

    assert response.status_code == 400
    assert Document.objects.count() == 0


def test_oversized_pdf_rejected(org_with_roles, client_for):
    org, users = org_with_roles

    file = SimpleUploadedFile(
        "large.pdf",
        b"%PDF-" + b"x" * (25 * 1024 * 1024 - 5),
        content_type="application/pdf",
    )

    response = client_for(users["ADMIN"]).post(
        reverse("document-list", kwargs={"org_id": org.id}),
        {"file": file},
        format="multipart",
    )

    assert response.status_code == 400
    assert Document.objects.count() == 0


def test_missing_file_rejected(org_with_roles, client_for):
    org, users = org_with_roles

    response = client_for(users["ADMIN"]).post(
        reverse("document-list", kwargs={"org_id": org.id}),
        {},
        format="multipart",
    )

    assert response.status_code == 400


def test_employee_cannot_upload(org_with_roles, client_for):
    org, users = org_with_roles

    response = client_for(users["EMPLOYEE"]).post(
        reverse("document-list", kwargs={"org_id": org.id}),
        {"file": pdf_file()},
        format="multipart",
    )

    assert response.status_code == 403
    assert Document.objects.count() == 0


def test_outsider_cannot_upload(
    org_with_roles, make_user, client_for
):
    org, _ = org_with_roles
    outsider = make_user("outsider@example.test")

    response = client_for(outsider).post(
        reverse("document-list", kwargs={"org_id": org.id}),
        {"file": pdf_file()},
        format="multipart",
    )

    assert response.status_code == 403


def test_anonymous_cannot_upload(org_with_roles, client_for):
    org, _ = org_with_roles

    response = client_for().post(
        reverse("document-list", kwargs={"org_id": org.id}),
        {"file": pdf_file()},
        format="multipart",
    )

    assert response.status_code == 401


def test_document_list_is_organization_scoped(
    org_with_roles, make_user, client_for
):
    from organizations.models import Organization

    org, users = org_with_roles
    outsider = make_user("other@example.test")

    other_org = Organization.objects.create(
        name="Other Organization",
        slug="other-organization",
        created_by=outsider,
    )

    own_document = Document.objects.create(
        organization=org,
        uploaded_by=users["ADMIN"],
        title="Own Document",
        original_filename="own.pdf",
        size_bytes=100,
        sha256="a" * 64,
    )

    Document.objects.create(
        organization=other_org,
        uploaded_by=outsider,
        title="Private Document",
        original_filename="private.pdf",
        size_bytes=100,
        sha256="b" * 64,
    )

    response = client_for(users["EMPLOYEE"]).get(
        reverse("document-list", kwargs={"org_id": org.id})
    )

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["id"] == str(own_document.id)


def test_outsider_cannot_list_documents(
    org_with_roles, make_user, client_for
):
    org, _ = org_with_roles
    outsider = make_user("outsider@example.test")

    response = client_for(outsider).get(
        reverse("document-list", kwargs={"org_id": org.id})
    )

    assert response.status_code == 403


def test_anonymous_cannot_list_documents(
    org_with_roles, client_for
):
    org, _ = org_with_roles

    response = client_for().get(
        reverse("document-list", kwargs={"org_id": org.id})
    )

    assert response.status_code == 401
