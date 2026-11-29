import uuid

from django.db import transaction
from django.utils.text import slugify
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from core.permissions import IsOrgMember
from .models import Organization, Membership
from .serializers import OrganizationSerializer


class OrganizationListCreateView(generics.ListCreateAPIView):
    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Organization.objects.filter(
            memberships__user=self.request.user,
            memberships__status=Membership.Status.ACTIVE,
        ).distinct().order_by("created_at")

    @transaction.atomic
    def perform_create(self, serializer):
        name = serializer.validated_data["name"]
        slug = f"{slugify(name)[:17] or 'org'}-{uuid.uuid4().hex}"

        org = serializer.save(
            created_by=self.request.user,
            slug=slug,
        )

        Membership.objects.create(
            organization=org,
            user=self.request.user,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )


class OrganizationDetailView(generics.RetrieveAPIView):
    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated, IsOrgMember]
    queryset = Organization.objects.all()
    lookup_url_kwarg = "org_id"

from core.permissions import require_role
from .serializers import MembershipSerializer


class OrganizationMembersView(generics.ListAPIView):
    serializer_class = MembershipSerializer
    permission_classes = [
        IsAuthenticated,
        require_role("ADMIN"),
    ]

    def get_queryset(self):
        return Membership.objects.filter(
            organization_id=self.kwargs["org_id"],
            status=Membership.Status.ACTIVE,
        ).select_related("user").order_by("created_at")

import hashlib
import secrets
from datetime import timedelta

from django.db import IntegrityError
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response

from .serializers import (
    InvitationSerializer,
    AcceptInvitationSerializer,
)


class OrganizationInviteView(APIView):
    permission_classes = [
        IsAuthenticated,
        require_role("ADMIN"),
    ]

    def post(self, request, org_id):
        serializer = InvitationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"].lower()
        role = serializer.validated_data["role"]

        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()

        invitation = Membership.objects.create(
            organization_id=org_id,
            role=role,
            status=Membership.Status.INVITED,
            invite_email=email,
            invite_token_hash=token_hash,
            invite_expires_at=timezone.now() + timedelta(days=7),
            invited_by=request.user,
        )

        return Response(
            {
                "id": str(invitation.id),
                "email": email,
                "role": role,
                "token": token,
                "expires_at": invitation.invite_expires_at,
            },
            status=201,
        )


class AcceptInvitationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AcceptInvitationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        token = serializer.validated_data["token"]
        token_hash = hashlib.sha256(token.encode()).hexdigest()

        try:
            with transaction.atomic():
                invitation = Membership.objects.select_for_update().filter(
                    invite_token_hash=token_hash,
                    status=Membership.Status.INVITED,
                ).first()

                if (
                    invitation is None
                    or invitation.invite_expires_at is None
                    or invitation.invite_expires_at <= timezone.now()
                ):
                    return Response(
                        {"detail": "Invalid or expired invitation."},
                        status=400,
                    )

                if (
                    not request.user.email
                    or request.user.email.casefold()
                    != invitation.invite_email.casefold()
                ):
                    return Response(
                        {"detail": "Invitation email does not match."},
                        status=403,
                    )

                if Membership.objects.filter(
                    organization=invitation.organization,
                    user=request.user,
                ).exists():
                    return Response(
                        {"detail": "Membership already exists."},
                        status=409,
                    )

                invitation.user = request.user
                invitation.status = Membership.Status.ACTIVE
                invitation.invite_token_hash = ""
                invitation.invite_expires_at = None
                invitation.save()

        except IntegrityError:
            return Response(
                {"detail": "Membership conflict."},
                status=409,
            )

        return Response(
            {"detail": "Invitation accepted."},
            status=200,
        )
