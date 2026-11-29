from django.urls import path
from .views import (
    OrganizationListCreateView,
    OrganizationDetailView,
)

urlpatterns = [
    path("", OrganizationListCreateView.as_view(), name="org-list"),
    path("<uuid:org_id>/", OrganizationDetailView.as_view(), name="org-detail"),
]

from .views import OrganizationMembersView

urlpatterns += [
    path(
        "<uuid:org_id>/members/",
        OrganizationMembersView.as_view(),
        name="org-members",
    ),
]

from .views import OrganizationInviteView, AcceptInvitationView

urlpatterns += [
    path(
        "<uuid:org_id>/invite/",
        OrganizationInviteView.as_view(),
        name="org-invite",
    ),
    path(
        "invitations/accept/",
        AcceptInvitationView.as_view(),
        name="invite-accept",
    ),
]
