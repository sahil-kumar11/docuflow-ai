from django.urls import reverse

from organizations.models import Organization, Membership


def test_create_organization(make_user, client_for):
    user = make_user("owner@example.test")
    response = client_for(user).post(
        reverse("org-list"),
        {"name": "New Organization"},
        format="json",
    )

    assert response.status_code == 201

    org = Organization.objects.get(id=response.data["id"])

    assert org.created_by == user
    assert Membership.objects.filter(
        organization=org,
        user=user,
        role="ADMIN",
        status="ACTIVE",
    ).exists()


def test_list_only_own_organizations(
    org_with_roles, make_user, client_for
):
    org, users = org_with_roles
    outsider = make_user("outsider@example.test")

    Organization.objects.create(
        name="Other Organization",
        slug="other-organization",
        created_by=outsider,
    )

    response = client_for(users["ADMIN"]).get(
        reverse("org-list")
    )

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["id"] == str(org.id)


def test_member_can_read_organization(org_with_roles, client_for):
    org, users = org_with_roles

    response = client_for(users["EMPLOYEE"]).get(
        reverse("org-detail", kwargs={"org_id": org.id})
    )

    assert response.status_code == 200


def test_non_member_cannot_read_organization(
    org_with_roles, make_user, client_for
):
    org, _ = org_with_roles
    outsider = make_user("outsider@example.test")

    response = client_for(outsider).get(
        reverse("org-detail", kwargs={"org_id": org.id})
    )

    assert response.status_code == 403


def test_anonymous_cannot_list_organizations(client_for):
    response = client_for().get(reverse("org-list"))

    assert response.status_code == 401
