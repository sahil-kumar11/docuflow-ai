from rest_framework import serializers
from .models import Organization


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ("id", "name", "slug", "created_at")
        read_only_fields = ("id", "slug", "created_at")

from .models import Membership


class MembershipSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(
        source="user.email",
        read_only=True,
    )

    class Meta:
        model = Membership
        fields = ("id", "user", "email", "role", "status")
        read_only_fields = fields

class InvitationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(
        choices=Membership.Role.choices,
        default=Membership.Role.EMPLOYEE,
    )


class AcceptInvitationSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=128)
