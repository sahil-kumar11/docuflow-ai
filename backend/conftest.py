import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from organizations.models import Organization, Membership


@pytest.fixture
def make_user(db):
    def _make(email, password="Test-password-123"):
        return get_user_model().objects.create_user(
            username=email,
            email=email,
            password=password,
        )
    return _make


@pytest.fixture
def org_with_roles(make_user):
    users = {
        role: make_user(f"{role.lower()}@example.test")
        for role in ("ADMIN", "MANAGER", "EMPLOYEE")
    }

    org = Organization.objects.create(
        name="Test Organization",
        slug="test-organization",
        created_by=users["ADMIN"],
    )

    for role, user in users.items():
        Membership.objects.create(
            organization=org,
            user=user,
            role=role,
            status=Membership.Status.ACTIVE,
        )

    return org, users


@pytest.fixture
def client_for():
    def _client(user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user=user)
        return client
    return _client
