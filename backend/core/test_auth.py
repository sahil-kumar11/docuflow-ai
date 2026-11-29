from datetime import timedelta

import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken


@pytest.fixture
def auth_context(org_with_roles):
    org, users = org_with_roles
    url = reverse("rbac-check", kwargs={"org_id": org.id})
    return url, users


def test_valid_access_token(auth_context):
    url, users = auth_context
    token = RefreshToken.for_user(users["ADMIN"]).access_token

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    assert client.get(url).status_code == 200


def test_invalid_access_token(auth_context):
    url, _ = auth_context

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer invalid-token")

    assert client.get(url).status_code == 401


def test_expired_access_token(auth_context):
    url, users = auth_context
    token = RefreshToken.for_user(users["ADMIN"]).access_token
    token.set_exp(lifetime=timedelta(days=-1))

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    assert client.get(url).status_code == 401


def test_refresh_token_cannot_access_protected_api(auth_context):
    url, users = auth_context
    token = RefreshToken.for_user(users["ADMIN"])

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    assert client.get(url).status_code == 401


def test_valid_token_without_required_role(auth_context):
    url, users = auth_context
    token = RefreshToken.for_user(users["EMPLOYEE"]).access_token

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    assert client.get(url).status_code == 403
