from django.urls import path

from . import views


urlpatterns = [

    path(
        "create/",
        views.create_community,
        name="create_community"
    ),

    path(
        "join/",
        views.join_community,
        name="join_community"
    ),

    path(
        "<int:community_id>/memberships/",
        views.manage_memberships,
        name="manage_memberships"
    ),

    path(
        "<int:community_id>/invitation-code/regenerate/",
        views.regenerate_invitation_code,
        name="regenerate_invitation_code"
    ),

    path(
        "<int:community_id>/memberships/<int:membership_id>/approve/",
        views.approve_membership,
        name="approve_membership"
    ),

    path(
        "<int:community_id>/memberships/<int:membership_id>/reject/",
        views.reject_membership,
        name="reject_membership"
    ),

    path(
        "<int:community_id>/memberships/<int:membership_id>/role/<str:new_role>/",
        views.change_member_role,
        name="change_member_role"
    ),
]