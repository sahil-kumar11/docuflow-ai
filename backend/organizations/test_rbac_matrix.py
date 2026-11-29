import pytest
from django.urls import reverse

from organizations.models import Organization, Membership


@pytest.mark.parametrize(
    "role, expected",
    [
        ("ADMIN", 200),
        ("MANAGER", 403),
        ("EMPLOYEE", 403),
    ],
)
def test_members_list_permission(
    org_with_roles, client_for, role, expected
):
    org, users = org_with_roles
    url = reverse("org-members", kwargs={"org_id": org.id})

    response = client_for(users[role]).get(url)

    assert response.status_code == expected


def test_outsider_cannot_list_members(
    org_with_roles, make_user, client_for
):
    org, _ = org_with_roles
    outsider = make_user("outsider@example.test")

    url = reverse("org-members", kwargs={"org_id": org.id})

    assert client_for(outsider).get(url).status_code == 403


def test_anonymous_cannot_list_members(
    org_with_roles, client_for
):
    org, _ = org_with_roles
    url = reverse("org-members", kwargs={"org_id": org.id})

    assert client_for().get(url).status_code == 401


def test_removed_admin_cannot_list_members(
    org_with_roles, client_for
):
    org, users = org_with_roles

    Membership.objects.filter(
        organization=org,
        user=users["ADMIN"],
    ).update(status=Membership.Status.REMOVED)

    url = reverse("org-members", kwargs={"org_id": org.id})

    assert client_for(users["ADMIN"]).get(url).status_code == 403


def test_members_list_is_organization_scoped(
    org_with_roles, make_user, client_for
):
    org, users = org_with_roles
    outsider = make_user("other@example.test")

    other_org = Organization.objects.create(
        name="Other Organization",
        slug="other-organization",
        created_by=outsider,
    )

    Membership.objects.create(
        organization=other_org,
        user=outsider,
        role="ADMIN",
        status="ACTIVE",
    )

    url = reverse("org-members", kwargs={"org_id": org.id})
    response = client_for(users["ADMIN"]).get(url)

    assert response.status_code == 200
    assert len(response.data) == 3

    assert {row["user"] for row in response.data} == {
        user.pk for user in users.values()
    }

    for row in response.data:
        assert "invite_token_hash" not in row
