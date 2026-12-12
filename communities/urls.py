
from django.urls import path

from . import views


urlpatterns = [

    # Create a community
    path(
        "create/",
        views.create_community,
        name="create_community"
    ),

    # Join a community
    path(
        "join/",
        views.join_community,
        name="join_community"
    ),

    # View pending membership requests
    path(
        "<int:community_id>/memberships/",
        views.manage_memberships,
        name="manage_memberships"
    ),

    # Approve a membership request
    path(
        "<int:community_id>/memberships/<int:membership_id>/approve/",
        views.approve_membership,
        name="approve_membership"
    ),

    # Reject a membership request
    path(
        "<int:community_id>/memberships/<int:membership_id>/reject/",
        views.reject_membership,
        name="reject_membership"
    ),
        # Change an approved member's role
    path(
        "<int:community_id>/memberships/<int:membership_id>/role/<str:new_role>/",
        views.change_member_role,
        name="change_member_role"
    ),
        # Change an approved member's role
    path(
        "<int:community_id>/memberships/<int:membership_id>/role/<str:new_role>/",
        views.change_member_role,
        name="change_member_role"
    ),

]
