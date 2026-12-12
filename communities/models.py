
import secrets
import string

from django.conf import settings
from django.db import models


def generate_invitation_code():
    """Generate a random 10-character invitation code."""

    characters = string.ascii_uppercase + string.digits

    return "".join(
        secrets.choice(characters)
        for _ in range(10)
    )


class Community(models.Model):

    name = models.CharField(
        max_length=150
    )

    description = models.TextField(
        blank=True
    )

    location = models.CharField(
        max_length=255
    )

    invitation_code = models.CharField(
        max_length=10,
        unique=True,
        default=generate_invitation_code,
        editable=False
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_communities"
    )

    is_active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return self.name



class Membership(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    class Role(models.TextChoices):
        OWNER = "OWNER", "Owner"
        ADMIN = "ADMIN", "Admin"
        MEMBER = "MEMBER", "Member"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_memberships"
    )

    community = models.ForeignKey(
        Community,
        on_delete=models.CASCADE,
        related_name="memberships"
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING
    )

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.MEMBER
    )

    joined_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "community"],
                name="unique_user_community_membership"
            ),
            models.UniqueConstraint(
                fields=["community"],
                condition=models.Q(role="OWNER"),
                name="unique_community_owner"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    role__in=["OWNER", "ADMIN", "MEMBER"]
                ),
                name="valid_membership_role"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["PENDING", "APPROVED", "REJECTED"]
                ),
                name="valid_membership_status"
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(role="OWNER")
                    | models.Q(status="APPROVED")
                ),
                name="owner_must_be_approved"
            )
        ]


    def __str__(self):
        return (
            f"{self.user.username} - "
            f"{self.community.name} "
            f"({self.role}, {self.status})"
        )
