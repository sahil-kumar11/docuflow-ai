
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from organizations.models import Organization, Membership
from core.mixins import OrgScopedMixin


class RBACTests(APITestCase):

    def setUp(self):
        User = get_user_model()

        self.admin = User.objects.create_user(
            username="rbac_admin", password="test-password"
        )
        self.manager = User.objects.create_user(
            username="rbac_manager", password="test-password"
        )
        self.employee = User.objects.create_user(
            username="rbac_employee", password="test-password"
        )
        self.outsider = User.objects.create_user(
            username="rbac_outsider", password="test-password"
        )

        self.org = Organization.objects.create(
            name="RBAC Test Organization",
            slug="rbac-test-organization",
            created_by=self.admin,
        )

        for user, role in [
            (self.admin, "ADMIN"),
            (self.manager, "MANAGER"),
            (self.employee, "EMPLOYEE"),
        ]:
            Membership.objects.create(
                organization=self.org,
                user=user,
                role=role,
                status=Membership.Status.ACTIVE,
            )

        self.url = reverse(
            "rbac-check",
            kwargs={"org_id": self.org.id},
        )

    def check_access(self, user, expected_status):
        self.client.force_authenticate(user=user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, expected_status)
        return response

    def test_employee_denied(self):
        self.check_access(self.employee, 403)

    def test_manager_allowed(self):
        response = self.check_access(self.manager, 200)
        self.assertEqual(response.data["your_role"], "MANAGER")

    def test_admin_allowed(self):
        self.check_access(self.admin, 200)

    def test_non_member_denied(self):
        self.check_access(self.outsider, 403)

    def test_anonymous_denied(self):
        self.client.force_authenticate(user=None)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_removed_member_denied(self):
        Membership.objects.filter(
            organization=self.org,
            user=self.employee,
        ).update(status=Membership.Status.REMOVED)

        self.check_access(self.employee, 403)

    def test_org_scoped_queryset(self):
        other_org = Organization.objects.create(
            name="Other Organization",
            slug="other-organization",
            created_by=self.outsider,
        )

        other_membership = Membership.objects.create(
            organization=other_org,
            user=self.outsider,
            role="ADMIN",
            status=Membership.Status.ACTIVE,
        )

        class BaseQuery:
            def get_queryset(self):
                return Membership.objects.all()

        class ScopedQuery(OrgScopedMixin, BaseQuery):
            pass

        view = ScopedQuery()
        view.kwargs = {"org_id": self.org.id}

        result = list(view.get_queryset())

        self.assertTrue(result)
        self.assertTrue(
            all(m.organization_id == self.org.id for m in result)
        )
        self.assertNotIn(other_membership, result)
