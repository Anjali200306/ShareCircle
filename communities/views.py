from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db import transaction

from .models import Community, Membership, generate_invitation_code
from .forms import CommunityCreateForm, JoinCommunityForm
from .permissions import is_community_admin, is_community_owner


# =====================================================
# 1. CREATE COMMUNITY
# =====================================================

@login_required
def create_community(request):

    if request.method == "POST":
        form = CommunityCreateForm(request.POST)

        if form.is_valid():
            with transaction.atomic():
                community = form.save(commit=False)
                community.created_by = request.user
                community.save()

                Membership.objects.create(
                    user=request.user,
                    community=community,
                    status=Membership.Status.APPROVED,
                    role=Membership.Role.OWNER
                )

            messages.success(
                request,
                "Your community has been created successfully!"
            )

            return redirect("home")

    else:
        form = CommunityCreateForm()

    return render(
        request,
        "communities/create_community.html",
        {"form": form}
    )


# =====================================================
# 2. JOIN COMMUNITY
# =====================================================

@login_required
def join_community(request):

    if request.method == "POST":
        form = JoinCommunityForm(request.POST)

        if form.is_valid():
            invitation_code = form.cleaned_data["invitation_code"]

            try:
                community = Community.objects.get(
                    invitation_code=invitation_code,
                    is_active=True
                )

            except Community.DoesNotExist:
                messages.error(
                    request,
                    "Invalid invitation code or community is inactive."
                )

                return render(
                    request,
                    "communities/join_community.html",
                    {"form": form}
                )

            membership, created = Membership.objects.get_or_create(
                user=request.user,
                community=community,
                defaults={
                    "status": Membership.Status.PENDING
                }
            )

            if not created:

                if membership.status == Membership.Status.PENDING:
                    messages.info(
                        request,
                        "Your membership request is already pending."
                    )

                elif membership.status == Membership.Status.APPROVED:
                    messages.info(
                        request,
                        "You are already a member of this community."
                    )

                elif membership.status == Membership.Status.REJECTED:
                    messages.error(
                        request,
                        "Your previous request was rejected. "
                        "Please contact the community admin."
                    )

            else:
                messages.success(
                    request,
                    f"Your request to join {community.name} "
                    "has been submitted!"
                )

            return redirect("home")

    else:
        form = JoinCommunityForm()

    return render(
        request,
        "communities/join_community.html",
        {"form": form}
    )


# =====================================================
# 3. MANAGE COMMUNITY MEMBERSHIPS
# =====================================================

@login_required
def manage_memberships(request, community_id):

    community = get_object_or_404(
        Community,
        id=community_id,
        is_active=True
    )

    # Only approved OWNER and ADMIN can access this page.
    if not is_community_admin(request.user, community):
        messages.error(
            request,
            "You do not have permission to manage this community."
        )
        return redirect("home")

    pending_memberships = Membership.objects.filter(
        community=community,
        status=Membership.Status.PENDING
    ).select_related("user").order_by("joined_at")

    approved_memberships = Membership.objects.filter(
        community=community,
        status=Membership.Status.APPROVED
    ).select_related("user").order_by("user__username")

    owner = is_community_owner(request.user, community)

    # Only the owner receives the invitation code in the template context.
    context = {
        "community": community,
        "pending_memberships": pending_memberships,
        "approved_memberships": approved_memberships,
        "is_owner": owner,
    }

    if owner:
        context["invitation_code"] = community.invitation_code

        context["whatsapp_message"] = (
            f"Join my ShareCircle community: {community.name}. "
            f"Use this invitation code: {community.invitation_code}"
        )

    return render(
        request,
        "communities/manage_memberships.html",
        context
    )


# =====================================================
# 4. REGENERATE INVITATION CODE - OWNER ONLY
# =====================================================

@login_required
@require_POST
def regenerate_invitation_code(request, community_id):

    with transaction.atomic():

        community = get_object_or_404(
            Community.objects.select_for_update(),
            id=community_id,
            is_active=True
        )

        # Admins and ordinary members are not allowed.
        if not is_community_owner(request.user, community):
            messages.error(
                request,
                "Only the community owner can regenerate the invitation code."
            )

            return redirect(
                "manage_memberships",
                community_id=community.id
            )

        # Generate a code that is not already assigned to another community.
        new_code = generate_invitation_code()

        while Community.objects.filter(
            invitation_code=new_code
        ).exists():
            new_code = generate_invitation_code()

        community.invitation_code = new_code

        community.save(
            update_fields=["invitation_code", "updated_at"]
        )

    messages.success(
        request,
        "Your invitation code has been regenerated. "
        "The previous code is no longer valid."
    )

    return redirect(
        "manage_memberships",
        community_id=community.id
    )


# =====================================================
# 5. APPROVE MEMBERSHIP REQUEST
# =====================================================

@login_required
@require_POST
def approve_membership(request, community_id, membership_id):

    community = get_object_or_404(
        Community,
        id=community_id,
        is_active=True
    )

    if not is_community_admin(request.user, community):
        messages.error(
            request,
            "You do not have permission to approve requests."
        )
        return redirect("home")

    with transaction.atomic():

        membership = get_object_or_404(
            Membership.objects.select_for_update(),
            id=membership_id,
            community=community,
            status=Membership.Status.PENDING
        )

        if membership.user_id == request.user.id:
            messages.error(
                request,
                "You cannot approve your own membership request."
            )
            return redirect(
                "manage_memberships",
                community_id=community.id
            )

        membership.status = Membership.Status.APPROVED

        membership.save(
            update_fields=["status", "updated_at"]
        )

    messages.success(
        request,
        f"{membership.user.username} has been approved."
    )

    return redirect(
        "manage_memberships",
        community_id=community.id
    )


# =====================================================
# 6. REJECT MEMBERSHIP REQUEST
# =====================================================

@login_required
@require_POST
def reject_membership(request, community_id, membership_id):

    community = get_object_or_404(
        Community,
        id=community_id,
        is_active=True
    )

    if not is_community_admin(request.user, community):
        messages.error(
            request,
            "You do not have permission to reject requests."
        )
        return redirect("home")

    with transaction.atomic():

        membership = get_object_or_404(
            Membership.objects.select_for_update(),
            id=membership_id,
            community=community,
            status=Membership.Status.PENDING
        )

        if membership.user_id == request.user.id:
            messages.error(
                request,
                "You cannot reject your own membership request."
            )
            return redirect(
                "manage_memberships",
                community_id=community.id
            )

        membership.status = Membership.Status.REJECTED

        membership.save(
            update_fields=["status", "updated_at"]
        )

    messages.success(
        request,
        f"{membership.user.username}'s request has been rejected."
    )

    return redirect(
        "manage_memberships",
        community_id=community.id
    )


# =====================================================
# 7. CHANGE COMMUNITY MEMBER ROLE - OWNER ONLY
# =====================================================

@login_required
@require_POST
def change_member_role(request, community_id, membership_id, new_role):

    allowed_roles = [
        Membership.Role.MEMBER,
        Membership.Role.ADMIN
    ]

    if new_role not in allowed_roles:
        messages.error(
            request,
            "Invalid role selected."
        )
        return redirect("home")

    community = get_object_or_404(
        Community,
        id=community_id,
        is_active=True
    )

    with transaction.atomic():

        community = Community.objects.select_for_update().get(
            id=community.id
        )

        if not is_community_owner(request.user, community):
            messages.error(
                request,
                "Only the community OWNER can change member roles."
            )
            return redirect(
                "manage_memberships",
                community_id=community.id
            )

        membership = get_object_or_404(
            Membership.objects.select_for_update(),
            id=membership_id,
            community=community,
            status=Membership.Status.APPROVED
        )

        if membership.role == Membership.Role.OWNER:
            messages.error(
                request,
                "The community OWNER role cannot be changed here."
            )
            return redirect(
                "manage_memberships",
                community_id=community.id
            )

        if membership.role == new_role:
            messages.info(
                request,
                "The member already has this role."
            )
            return redirect(
                "manage_memberships",
                community_id=community.id
            )

        old_role = membership.role
        membership.role = new_role

        membership.save(
            update_fields=["role", "updated_at"]
        )

    messages.success(
        request,
        f"{membership.user.username}'s role "
        f"was changed from {old_role} to {new_role}."
    )

    return redirect(
        "manage_memberships",
        community_id=community.id
    )