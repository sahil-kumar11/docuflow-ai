import hashlib
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from organizations.models import Membership


@pytest.fixture
def invitation(org_with_roles, client_for):
    org, users = org_with_roles

    response = client_for(users["ADMIN"]).post(
        reverse("org-invite", kwargs={"org_id": org.id}),
        {
            "email": "invitee@example.test",
            "role": "EMPLOYEE",
        },
        format="json",
    )

    assert response.status_code == 201
    return response.data


def test_invitation_token_is_hashed(invitation):
    membership = Membership.objects.get(id=invitation["id"])

    assert membership.status == "INVITED"
    assert membership.user is None
    assert membership.invite_token_hash != invitation["token"]

    assert membership.invite_token_hash == hashlib.sha256(
        invitation["token"].encode()
    ).hexdigest()

    assert membership.invite_expires_at > timezone.now()


@pytest.mark.parametrize("role", ["MANAGER", "EMPLOYEE"])
def test_non_admin_cannot_invite(
    org_with_roles, client_for, role
):
    org, users = org_with_roles

    response = client_for(users[role]).post(
        reverse("org-invite", kwargs={"org_id": org.id}),
        {"email": "invitee@example.test"},
        format="json",
    )

    assert response.status_code == 403


def test_accept_valid_invitation(
    invitation, make_user, client_for
):
    user = make_user("invitee@example.test")
    client = client_for(user)

    response = client.post(
        reverse("invite-accept"),
        {"token": invitation["token"]},
        format="json",
    )

    assert response.status_code == 200

    membership = Membership.objects.get(id=invitation["id"])

    assert membership.user == user
    assert membership.status == "ACTIVE"
    assert membership.role == "EMPLOYEE"
    assert membership.invite_token_hash == ""

    replay = client.post(
        reverse("invite-accept"),
        {"token": invitation["token"]},
        format="json",
    )

    assert replay.status_code == 400


def test_wrong_email_cannot_accept(
    invitation, make_user, client_for
):
    user = make_user("wrong@example.test")

    response = client_for(user).post(
        reverse("invite-accept"),
        {"token": invitation["token"]},
        format="json",
    )

    assert response.status_code == 403

    membership = Membership.objects.get(id=invitation["id"])
    assert membership.status == "INVITED"


def test_expired_invitation_rejected(
    invitation, make_user, client_for
):
    user = make_user("invitee@example.test")

    Membership.objects.filter(id=invitation["id"]).update(
        invite_expires_at=timezone.now() - timedelta(days=1)
    )

    response = client_for(user).post(
        reverse("invite-accept"),
        {"token": invitation["token"]},
        format="json",
    )

    assert response.status_code == 400


def test_invalid_invitation_token(make_user, client_for):
    user = make_user("invitee@example.test")

    response = client_for(user).post(
        reverse("invite-accept"),
        {"token": "invalid-token"},
        format="json",
    )

    assert response.status_code == 400


def test_anonymous_cannot_accept(invitation, client_for):
    response = client_for().post(
        reverse("invite-accept"),
        {"token": invitation["token"]},
        format="json",
    )

    assert response.status_code == 401


def test_existing_membership_cannot_accept(
    invitation, make_user, client_for
):
    user = make_user("invitee@example.test")
    pending = Membership.objects.get(id=invitation["id"])

    Membership.objects.create(
        organization=pending.organization,
        user=user,
        role="EMPLOYEE",
        status="ACTIVE",
    )

    response = client_for(user).post(
        reverse("invite-accept"),
        {"token": invitation["token"]},
        format="json",
    )

    assert response.status_code == 409
