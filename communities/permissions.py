
from .models import Membership


def is_approved_member(user, community):
    """
    Check whether a user has approved membership
    in a particular community.
    """

    if not user.is_authenticated:
        return False

    return Membership.objects.filter(
        user=user,
        community=community,
        status=Membership.Status.APPROVED
    ).exists()


def has_community_role(user, community, roles):
    """
    Check whether a user has an approved membership
    with one of the specified community roles.
    """

    if not user.is_authenticated:
        return False

    return Membership.objects.filter(
        user=user,
        community=community,
        status=Membership.Status.APPROVED,
        role__in=roles
    ).exists()


def is_community_owner(user, community):
    """
    Only an approved OWNER can perform owner-level actions.
    """

    return has_community_role(
        user,
        community,
        [Membership.Role.OWNER]
    )


def is_community_admin(user, community):
    """
    OWNER and ADMIN can perform membership administration.
    """

    return has_community_role(
        user,
        community,
        [
            Membership.Role.OWNER,
            Membership.Role.ADMIN
        ]
    )