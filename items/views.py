
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from communities.models import Membership
from notifications.models import Notification

from .forms import ItemForm, BorrowRequestForm
from .image_processing import process_item_image
from .models import (
    Item,
    ItemCommunity,
    BorrowRequest,
    BorrowingTransaction,
)


# --------------------------------------------------
# HELPER: CHECK DATE-BASED ITEM AVAILABILITY
# --------------------------------------------------

def get_conflicting_borrow_requests(
    item,
    start_date,
    end_date,
    exclude_request_id=None,
    statuses=None,
):
    """
    Returns borrowing requests whose dates overlap
    the requested date range.

    By default, pending and approved requests reserve dates.
    """

    if statuses is None:
        statuses = [
            BorrowRequest.Status.PENDING,
            BorrowRequest.Status.APPROVED,
        ]

    conflicting_requests = BorrowRequest.objects.filter(
        item=item,
        status__in=statuses,
        start_date__lte=end_date,
        end_date__gte=start_date,
    )

    if exclude_request_id is not None:
        conflicting_requests = conflicting_requests.exclude(
            pk=exclude_request_id
        )

    return conflicting_requests


# --------------------------------------------------
# CHECK DATE-SPECIFIC ITEM AVAILABILITY
# --------------------------------------------------

@login_required
def check_item_availability(request, item_id):

    if request.method != "GET":
        return JsonResponse(
            {
                "available": False,
                "message": "Invalid request method."
            },
            status=405
        )

    # Only allow access to items shared with the user
    # or owned by the user.
    item = get_object_or_404(
        Item.objects.filter(
            status=Item.Status.ACTIVE
        ).filter(
            Q(owner=request.user)
            |
            Q(
                community_listings__status=(
                    ItemCommunity.ListingStatus.ACTIVE
                ),
                community_listings__community__is_active=True,
                community_listings__community__memberships__user=request.user,
                community_listings__community__memberships__status=(
                    Membership.Status.APPROVED
                ),
            )
        ).distinct(),
        pk=item_id
    )

    if item.owner_id == request.user.id:
        return JsonResponse({
            "available": False,
            "message": "You cannot borrow your own item."
        })

    # Read selected dates.
    start_date = parse_date(
        request.GET.get("start_date", "")
    )
    end_date = parse_date(
        request.GET.get("end_date", "")
    )

    if not start_date or not end_date:
        return JsonResponse({
            "available": False,
            "message": "Please select valid start and end dates."
        })

    today = timezone.localdate()

    if start_date < today:
        return JsonResponse({
            "available": False,
            "message": "The start date cannot be in the past."
        })

    if end_date < start_date:
        return JsonResponse({
            "available": False,
            "message": "The end date cannot be before the start date."
        })

    borrowing_days = (end_date - start_date).days + 1

    if borrowing_days > item.max_lending_days:
        return JsonResponse({
            "available": False,
            "message": (
                f"This item can be borrowed for a maximum of "
                f"{item.max_lending_days} days."
            )
        })

    # Preserve the existing one-request-per-borrower rule.
    existing_request = BorrowRequest.objects.filter(
        borrower=request.user,
        item=item,
        status__in=[
            BorrowRequest.Status.PENDING,
            BorrowRequest.Status.APPROVED,
        ],
    ).exists()

    if existing_request:
        return JsonResponse({
            "available": False,
            "message": (
                "You already have a pending or approved request "
                "for this item."
            )
        })

    # Check for overlapping pending or approved requests.
    conflict_exists = get_conflicting_borrow_requests(
        item=item,
        start_date=start_date,
        end_date=end_date,
    ).exists()

    if conflict_exists:
        return JsonResponse({
            "available": False,
            "message": (
                "This item is already requested or reserved "
                "for some or all of these dates. Please choose "
                "different dates."
            )
        })

    return JsonResponse({
        "available": True,
        "message": "This item is available for your selected dates."
    })


# --------------------------------------------------
# 1. CREATE ITEM
# --------------------------------------------------

@login_required
def create_item(request):

    if request.method == "POST":

        form = ItemForm(
            request.POST,
            request.FILES,
            user=request.user
        )

        if form.is_valid():

            uploaded_image = form.cleaned_data.get("image")
            processed_image = None

            if uploaded_image:
                processed_image = process_item_image(uploaded_image)

            with transaction.atomic():

                item = form.save(commit=False)

                if processed_image:
                    item.image = processed_image

                item.owner = request.user
                item.status = Item.Status.DRAFT
                item.save()

                selected_communities = form.cleaned_data["communities"]

                ItemCommunity.objects.bulk_create([
                    ItemCommunity(
                        item=item,
                        community=community,
                        status=ItemCommunity.ListingStatus.ACTIVE
                    )
                    for community in selected_communities
                ])

                item.status = Item.Status.ACTIVE
                item.save(update_fields=["status", "updated_at"])

            messages.success(
                request,
                "Your item has been successfully shared!"
            )

            return redirect("home")

    else:
        form = ItemForm(user=request.user)

    return render(
        request,
        "items/create_item.html",
        {"form": form}
    )


# --------------------------------------------------
# 2. BROWSE ITEMS
# --------------------------------------------------

@login_required
def browse_items(request):

    items = Item.objects.filter(
        status=Item.Status.ACTIVE,
        community_listings__status=ItemCommunity.ListingStatus.ACTIVE,
        community_listings__community__memberships__user=request.user,
        community_listings__community__memberships__status=Membership.Status.APPROVED,
        community_listings__community__is_active=True,
    ).select_related(
        "owner",
        "category"
    ).distinct()

    # 1. Search by item name
    search_query = request.GET.get("search", "").strip()

    if search_query:
        items = items.filter(name__icontains=search_query)

    # 2. Filter by category
    selected_category = request.GET.get("category", "").strip()

    if selected_category:
        if selected_category.isdigit():
            items = items.filter(
                category_id=int(selected_category),
                category__is_active=True
            )
        else:
            selected_category = ""

    # 3. Filter by item condition
    selected_condition = request.GET.get("condition", "").strip()

    valid_conditions = [
        value for value, label in Item.Condition.choices
    ]

    if selected_condition in valid_conditions:
        items = items.filter(condition=selected_condition)
    else:
        selected_condition = ""

    # 4. Sorting
    selected_sort = request.GET.get("sort", "newest").strip()

    if selected_sort == "oldest":
        items = items.order_by("created_at")
    else:
        selected_sort = "newest"
        items = items.order_by("-created_at")

    # 5. Active categories available to this user
    categories = Item.objects.filter(
        status=Item.Status.ACTIVE,
        category__is_active=True,
        community_listings__status=ItemCommunity.ListingStatus.ACTIVE,
        community_listings__community__memberships__user=request.user,
        community_listings__community__memberships__status=Membership.Status.APPROVED,
        community_listings__community__is_active=True,
    ).values(
        "category_id",
        "category__name"
    ).distinct().order_by("category__name")

    # 6. Pagination: six items per page
    paginator = Paginator(items, 6)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # 7. Availability for today's date
    today = timezone.localdate()

    reserved_item_ids = set(
        BorrowRequest.objects.filter(
            item_id__in=page_obj.object_list.values_list("id", flat=True),
            status__in=[
                BorrowRequest.Status.PENDING,
                BorrowRequest.Status.APPROVED,
            ],
            start_date__lte=today,
            end_date__gte=today,
        ).values_list("item_id", flat=True)
    )

    for item in page_obj.object_list:
        item.reserved_today = item.id in reserved_item_ids

    return render(
        request,
        "items/browse_items.html",
        {
            "items": page_obj.object_list,
            "page_obj": page_obj,
            "categories": categories,
            "search_query": search_query,
            "selected_category": selected_category,
            "selected_condition": selected_condition,
            "selected_sort": selected_sort,
            "condition_choices": Item.Condition.choices,
        }
    )


# --------------------------------------------------
# 3. ITEM DETAILS
# --------------------------------------------------

@login_required
def item_detail(request, item_id):

    # Allow access only to active items that the user owns
    # or that are shared with one of their approved communities.
    item = get_object_or_404(
        Item.objects.filter(
            status=Item.Status.ACTIVE
        ).filter(
            Q(owner=request.user)
            |
            Q(
                community_listings__status=(
                    ItemCommunity.ListingStatus.ACTIVE
                ),
                community_listings__community__is_active=True,
                community_listings__community__memberships__user=request.user,
                community_listings__community__memberships__status=(
                    Membership.Status.APPROVED
                ),
            )
        ).select_related(
            "owner",
            "category"
        ).distinct(),
        pk=item_id
    )

    today = timezone.localdate()

    # Check whether the item is reserved today.
    reserved_today = BorrowRequest.objects.filter(
        item=item,
        status__in=[
            BorrowRequest.Status.PENDING,
            BorrowRequest.Status.APPROVED,
        ],
        start_date__lte=today,
        end_date__gte=today,
    ).exists()

    # Show only active community listings accessible to this user.
    active_communities = (
        ItemCommunity.objects.filter(
            item=item,
            status=ItemCommunity.ListingStatus.ACTIVE,
            community__is_active=True,
            community__memberships__user=request.user,
            community__memberships__status=Membership.Status.APPROVED,
        )
        .select_related("community")
        .values_list("community", flat=True)
    )

    active_communities = (
        item.community_listings.filter(
            status=ItemCommunity.ListingStatus.ACTIVE,
            community__is_active=True,
            community__memberships__user=request.user,
            community__memberships__status=Membership.Status.APPROVED,
        )
        .select_related("community")
    )

    active_communities = [
        listing.community
        for listing in active_communities
    ]

    # Find this user's existing pending or approved request.
    existing_borrow_request = None

    if item.owner_id != request.user.id:

        existing_borrow_request = (
            BorrowRequest.objects.filter(
                item=item,
                borrower=request.user,
                status__in=[
                    BorrowRequest.Status.PENDING,
                    BorrowRequest.Status.APPROVED,
                ],
            )
            .order_by("-created_at")
            .first()
        )

    return render(
        request,
        "items/item_detail.html",
        {
            "item": item,
            "reserved_today": reserved_today,
            "active_communities": active_communities,
            "existing_borrow_request": existing_borrow_request,
        }
    )


# --------------------------------------------------
# EDIT ITEM
# --------------------------------------------------

@login_required
def edit_item(request, item_id):

    item = get_object_or_404(
        Item,
        pk=item_id,
        owner=request.user
    )

    if item.status == Item.Status.ARCHIVED:
        messages.error(request, "Archived items cannot be edited.")
        return redirect("browse_items")

    if request.method == "POST":

        form = ItemForm(
            request.POST,
            request.FILES,
            instance=item,
            user=request.user
        )

        if form.is_valid():

            uploaded_image = form.cleaned_data.get("image")
            processed_image = None

            if uploaded_image:
                processed_image = process_item_image(uploaded_image)

            with transaction.atomic():

                updated_item = form.save(commit=False)

                if processed_image:
                    updated_item.image = processed_image

                updated_item.save()

                selected_communities = form.cleaned_data["communities"]

                ItemCommunity.objects.filter(
                    item=updated_item
                ).exclude(
                    community__in=selected_communities
                ).delete()

                for community in selected_communities:

                    listing, created = ItemCommunity.objects.get_or_create(
                        item=updated_item,
                        community=community,
                        defaults={
                            "status": ItemCommunity.ListingStatus.ACTIVE
                        }
                    )

                    if not created:
                        listing.status = ItemCommunity.ListingStatus.ACTIVE
                        listing.save(update_fields=["status"])

            messages.success(
                request,
                "Your item has been updated successfully!"
            )

            return redirect("item_detail", item_id=updated_item.id)

    else:

        form = ItemForm(
            instance=item,
            user=request.user
        )

        existing_community_ids = ItemCommunity.objects.filter(
            item=item,
            status=ItemCommunity.ListingStatus.ACTIVE,
            community__is_active=True
        ).values_list("community_id", flat=True)

        form.initial["communities"] = (
            form.fields["communities"].queryset.filter(
                id__in=existing_community_ids
            )
        )

    return render(
        request,
        "items/edit_item.html",
        {
            "form": form,
            "item": item,
        }
    )


# --------------------------------------------------
# DELETE ITEM
# --------------------------------------------------

@login_required
@require_POST
def delete_item(request, item_id):

    with transaction.atomic():

        item = get_object_or_404(
            Item.objects.select_for_update(),
            pk=item_id,
            owner=request.user
        )

        has_borrowing_history = BorrowRequest.objects.filter(
            item=item
        ).exists()

        if has_borrowing_history:

            item.status = Item.Status.ARCHIVED

            item.save(
                update_fields=["status", "updated_at"]
            )

            messages.success(
                request,
                "This item has borrowing history, so it has been archived."
            )

        else:

            item.delete()

            messages.success(
                request,
                "Your item has been permanently deleted."
            )

    return redirect("browse_items")


# --------------------------------------------------
# 4. CREATE BORROWING REQUEST
# --------------------------------------------------

@login_required
def create_borrow_request(request, item_id):

    item = get_object_or_404(
        Item,
        pk=item_id,
        status=Item.Status.ACTIVE
    )

    if item.owner_id == request.user.id:

        messages.error(
            request,
            "You cannot borrow your own item."
        )

        return redirect("item_detail", item_id=item.id)

    if request.method == "POST":

        form = BorrowRequestForm(
            request.POST,
            user=request.user,
            item=item
        )

        if form.is_valid():

            with transaction.atomic():

                # Lock the item to serialize request creation
                # and approval operations for this item.
                locked_item = get_object_or_404(
                    Item.objects.select_for_update(),
                    pk=item.id,
                    status=Item.Status.ACTIVE
                )

                start_date = form.cleaned_data["start_date"]
                end_date = form.cleaned_data["end_date"]

                # Check whether another pending or approved
                # request already reserves these dates.
                conflicting_request = get_conflicting_borrow_requests(
                    item=locked_item,
                    start_date=start_date,
                    end_date=end_date,
                ).exists()

                if conflicting_request:

                    messages.warning(
                        request,
                        "This item is already requested or reserved "
                        "for some or all of the selected dates. "
                        "Please choose different dates."
                    )

                else:

                    # Preserve the existing rule:
                    # one pending or approved request per borrower
                    # for the same item.
                    existing_request = BorrowRequest.objects.filter(
                        borrower=request.user,
                        item=locked_item,
                        status__in=[
                            BorrowRequest.Status.PENDING,
                            BorrowRequest.Status.APPROVED,
                        ],
                    ).exists()

                    if existing_request:

                        messages.warning(
                            request,
                            "You already have a pending or approved "
                            "request for this item."
                        )

                    else:

                        borrow_request = form.save(commit=False)
                        borrow_request.borrower = request.user
                        borrow_request.item = locked_item
                        borrow_request.status = BorrowRequest.Status.PENDING
                        borrow_request.save()

                        Notification.objects.create(
                            recipient=locked_item.owner,
                            message=(
                                f"{request.user.username} wants to borrow "
                                f"your {locked_item.name}."
                            ),
                            notification_type=(
                                Notification.NotificationType.BORROW_REQUEST
                            ),
                            related_borrow_request=borrow_request
                        )

                        messages.success(
                            request,
                            "Your borrowing request has been submitted successfully!"
                        )

            return redirect("item_detail", item_id=item.id)

    else:

        existing_request = BorrowRequest.objects.filter(
            borrower=request.user,
            item=item,
            status__in=[
                BorrowRequest.Status.PENDING,
                BorrowRequest.Status.APPROVED,
            ],
        ).exists()

        if existing_request:

            messages.warning(
                request,
                "You already have a pending or approved "
                "request for this item."
            )

            return redirect("item_detail", item_id=item.id)

        form = BorrowRequestForm(
            user=request.user,
            item=item
        )

    return render(
        request,
        "items/create_borrow_request.html",
        {
            "form": form,
            "item": item,
        }
    )


# --------------------------------------------------
# 5. OWNER BORROWING REQUESTS DASHBOARD
# --------------------------------------------------

@login_required
def owner_borrow_requests(request):

    borrow_requests = BorrowRequest.objects.filter(
        item__owner=request.user
    ).select_related(
        "item",
        "borrower",
        "community",
        "transaction"
    ).order_by("-created_at")

    return render(
        request,
        "items/owner_borrow_requests.html",
        {
            "borrow_requests": borrow_requests
        }
    )


# --------------------------------------------------
# 6. BORROWER DASHBOARD - MY BORROWINGS
# --------------------------------------------------

@login_required
def borrower_borrowings(request):

    borrow_requests = BorrowRequest.objects.filter(
        borrower=request.user
    ).select_related(
        "item",
        "item__owner",
        "community",
        "transaction"
    ).order_by("-created_at")

    return render(
        request,
        "items/borrower_borrowings.html",
        {
            "borrow_requests": borrow_requests
        }
    )


# --------------------------------------------------
# 7. APPROVE BORROWING REQUEST
# --------------------------------------------------

@login_required
@require_POST
def approve_borrow_request(request, request_id):

    with transaction.atomic():

        # Lock the item first so approval and request creation
        # use the same locking order.
        borrow_item = get_object_or_404(
            Item.objects.select_for_update(),
            borrow_requests__id=request_id,
            owner=request.user
        )

        borrow_request = get_object_or_404(
            BorrowRequest.objects.select_for_update().select_related(
                "community",
                "borrower"
            ),
            pk=request_id,
            item=borrow_item
        )

        if borrow_request.status != BorrowRequest.Status.PENDING:

            messages.error(
                request,
                "This request is no longer pending."
            )

        elif borrow_item.status != Item.Status.ACTIVE:

            messages.error(
                request,
                "This item is not currently active."
            )

        elif not ItemCommunity.objects.filter(
            item=borrow_item,
            community=borrow_request.community,
            status=ItemCommunity.ListingStatus.ACTIVE,
            community__is_active=True
        ).exists():

            messages.error(
                request,
                "This item is no longer shared with the selected community."
            )

        elif not Membership.objects.filter(
            user=borrow_request.borrower,
            community=borrow_request.community,
            status=Membership.Status.APPROVED
        ).exists():

            messages.error(
                request,
                "The borrower is no longer an approved member of this community."
            )

        else:

            # Only an already approved request blocks approval.
            # Other pending requests must remain approvable one at a time.
            overlapping_approved_request = (
                get_conflicting_borrow_requests(
                    item=borrow_item,
                    start_date=borrow_request.start_date,
                    end_date=borrow_request.end_date,
                    exclude_request_id=borrow_request.pk,
                    statuses=[BorrowRequest.Status.APPROVED],
                ).exists()
            )

            if overlapping_approved_request:

                messages.error(
                    request,
                    "Cannot approve this request because the item "
                    "is already booked for overlapping dates."
                )

            else:

                borrow_request.status = BorrowRequest.Status.APPROVED
                borrow_request.save(
                    update_fields=["status", "updated_at"]
                )

                BorrowingTransaction.objects.get_or_create(
                    borrow_request=borrow_request,
                    defaults={
                        "status": (
                            BorrowingTransaction.Status.HANDOVER_PENDING
                        )
                    }
                )

                Notification.objects.create(
                    recipient=borrow_request.borrower,
                    message=(
                        f"Your request for {borrow_item.name} "
                        f"has been approved."
                    ),
                    notification_type=(
                        Notification.NotificationType.REQUEST_APPROVED
                    ),
                    related_borrow_request=borrow_request
                )

                messages.success(
                    request,
                    "Borrowing request approved successfully! "
                    "A handover transaction has been created."
                )

    return redirect("owner_borrow_requests")


# --------------------------------------------------
# 8. REJECT BORROWING REQUEST
# --------------------------------------------------

@login_required
@require_POST
def reject_borrow_request(request, request_id):

    with transaction.atomic():

        borrow_request = get_object_or_404(
            BorrowRequest.objects.select_for_update().select_related(
                "item",
                "borrower"
            ),
            pk=request_id,
            item__owner=request.user
        )

        if borrow_request.status != BorrowRequest.Status.PENDING:

            messages.error(
                request,
                "Only pending requests can be rejected."
            )

        else:

            borrow_request.status = BorrowRequest.Status.REJECTED
            borrow_request.save(
                update_fields=["status", "updated_at"]
            )

            Notification.objects.create(
                recipient=borrow_request.borrower,
                message=(
                    f"Your request for {borrow_request.item.name} "
                    f"has been rejected."
                ),
                notification_type=(
                    Notification.NotificationType.REQUEST_REJECTED
                ),
                related_borrow_request=borrow_request
            )

            messages.success(
                request,
                "Borrowing request rejected successfully."
            )

    return redirect("owner_borrow_requests")


# --------------------------------------------------
# 9. OWNER CANCELS APPROVED REQUEST BEFORE HANDOVER
# --------------------------------------------------

@login_required
@require_POST
def cancel_approved_request(request, request_id):

    with transaction.atomic():

        borrow_item = get_object_or_404(
            Item.objects.select_for_update(),
            borrow_requests__id=request_id,
            owner=request.user
        )

        borrow_request = get_object_or_404(
            BorrowRequest.objects.select_for_update(),
            pk=request_id,
            item=borrow_item
        )

        if borrow_request.status != BorrowRequest.Status.APPROVED:

            messages.error(
                request,
                "Only approved borrowing requests can be cancelled."
            )

        else:

            borrowing_transaction = (
                BorrowingTransaction.objects.select_for_update()
                .filter(borrow_request=borrow_request)
                .first()
            )

            if borrowing_transaction:

                if (
                    borrowing_transaction.status
                    != BorrowingTransaction.Status.HANDOVER_PENDING
                    or borrowing_transaction.owner_handover_confirmed_at
                    or borrowing_transaction.borrower_handover_confirmed_at
                ):

                    messages.error(
                        request,
                        "This request cannot be cancelled because "
                        "the handover process has already started."
                    )

                    return redirect("owner_borrow_requests")

                # Remove only the unused transaction record.
                # Preserve the borrowing request history.
                borrowing_transaction.delete()

            borrow_request.status = BorrowRequest.Status.CANCELLED
            borrow_request.save(
                update_fields=["status", "updated_at"]
            )

            Notification.objects.create(
                recipient=borrow_request.borrower,
                message=(
                    f"Your approved request for {borrow_item.name} "
                    f"has been cancelled by the item owner."
                ),
                notification_type=(
                    Notification.NotificationType.REQUEST_CANCELLED
                ),
                related_borrow_request=borrow_request
            )

            messages.success(
                request,
                "The approved borrowing request has been cancelled successfully."
            )

    return redirect("owner_borrow_requests")


# --------------------------------------------------
# 10. OWNER HANDOVER CONFIRMATION
# --------------------------------------------------

@login_required
@require_POST
def confirm_owner_handover(request, transaction_id):

    with transaction.atomic():

        borrowing_transaction = get_object_or_404(
            BorrowingTransaction.objects.select_for_update().select_related(
                "borrow_request__item",
                "borrow_request__borrower",
            ),
            pk=transaction_id,
            borrow_request__item__owner=request.user
        )

        if borrowing_transaction.status != BorrowingTransaction.Status.HANDOVER_PENDING:

            messages.error(
                request,
                "This handover is no longer awaiting confirmation."
            )

        elif borrowing_transaction.owner_handover_confirmed_at:

            messages.warning(
                request,
                "You have already confirmed this handover."
            )

        else:

            borrow_request = borrowing_transaction.borrow_request

            borrowing_transaction.owner_handover_condition = (
                request.POST.get("condition", "").strip()
            )

            borrowing_transaction.owner_handover_confirmed_at = timezone.now()

            borrowing_transaction.save(
                update_fields=[
                    "owner_handover_condition",
                    "owner_handover_confirmed_at",
                    "updated_at",
                ]
            )

            Notification.objects.create(
                recipient=borrow_request.borrower,
                message=(
                    f"{request.user.username} has confirmed handing over "
                    f"{borrow_request.item.name} to you."
                ),
                notification_type=Notification.NotificationType.HANDOVER,
                related_borrow_request=borrow_request
            )

            if borrowing_transaction.borrower_handover_confirmed_at:

                borrowing_transaction.status = (
                    BorrowingTransaction.Status.ACTIVE
                )

                borrowing_transaction.save(
                    update_fields=["status", "updated_at"]
                )

            messages.success(
                request,
                "Your handover confirmation has been recorded."
            )

    return redirect("owner_borrow_requests")


# --------------------------------------------------
# 11. BORROWER HANDOVER CONFIRMATION
# --------------------------------------------------

@login_required
@require_POST
def confirm_borrower_handover(request, transaction_id):

    with transaction.atomic():

        borrowing_transaction = get_object_or_404(
            BorrowingTransaction.objects.select_for_update().select_related(
                "borrow_request__item",
                "borrow_request__borrower",
            ),
            pk=transaction_id,
            borrow_request__borrower=request.user
        )

        if borrowing_transaction.status != BorrowingTransaction.Status.HANDOVER_PENDING:

            messages.error(
                request,
                "This handover is no longer awaiting confirmation."
            )

        elif borrowing_transaction.borrower_handover_confirmed_at:

            messages.warning(
                request,
                "You have already confirmed this handover."
            )

        else:

            borrow_request = borrowing_transaction.borrow_request

            borrowing_transaction.borrower_handover_condition = (
                request.POST.get("condition", "").strip()
            )

            borrowing_transaction.borrower_handover_confirmed_at = timezone.now()

            borrowing_transaction.save(
                update_fields=[
                    "borrower_handover_condition",
                    "borrower_handover_confirmed_at",
                    "updated_at",
                ]
            )

            Notification.objects.create(
                recipient=borrow_request.item.owner,
                message=(
                    f"{request.user.username} has confirmed receiving "
                    f"{borrow_request.item.name}."
                ),
                notification_type=Notification.NotificationType.HANDOVER,
                related_borrow_request=borrow_request
            )

            if borrowing_transaction.owner_handover_confirmed_at:

                borrowing_transaction.status = (
                    BorrowingTransaction.Status.ACTIVE
                )

                borrowing_transaction.save(
                    update_fields=["status", "updated_at"]
                )

            messages.success(
                request,
                "Your handover confirmation has been recorded."
            )

    return redirect("borrower_borrowings")


# --------------------------------------------------
# 12. BORROWER INITIATES ITEM RETURN
# --------------------------------------------------

@login_required
@require_POST
def initiate_return(request, transaction_id):

    condition = request.POST.get("condition", "").strip()

    if not condition:
        messages.error(
            request,
            "Please describe the item's condition before requesting a return."
        )
        return redirect("borrower_borrowings")

    if len(condition) > 500:
        messages.error(
            request,
            "The condition description cannot exceed 500 characters."
        )
        return redirect("borrower_borrowings")

    with transaction.atomic():

        borrowing_transaction = get_object_or_404(
            BorrowingTransaction.objects.select_for_update().select_related(
                "borrow_request__item",
                "borrow_request__borrower",
            ),
            pk=transaction_id,
            borrow_request__borrower=request.user
        )

        if borrowing_transaction.status != BorrowingTransaction.Status.ACTIVE:

            messages.error(
                request,
                "This transaction is not currently eligible for return."
            )

        else:

            borrow_request = borrowing_transaction.borrow_request

            borrowing_transaction.borrower_return_condition = condition
            borrowing_transaction.return_requested_at = timezone.now()
            borrowing_transaction.status = (
                BorrowingTransaction.Status.RETURN_REQUESTED
            )

            borrowing_transaction.save(
                update_fields=[
                    "borrower_return_condition",
                    "return_requested_at",
                    "status",
                    "updated_at",
                ]
            )

            Notification.objects.create(
                recipient=borrow_request.item.owner,
                message=(
                    f"{request.user.username} has requested to return "
                    f"{borrow_request.item.name}."
                ),
                notification_type=Notification.NotificationType.RETURN,
                related_borrow_request=borrow_request
            )

            messages.success(
                request,
                "Your return request has been sent to the item owner."
            )

    return redirect("borrower_borrowings")


# --------------------------------------------------
# 13. OWNER CONFIRMS ITEM RETURN
# --------------------------------------------------

@login_required
@require_POST
def confirm_return(request, transaction_id):

    condition = request.POST.get("condition", "").strip()

    if not condition:
        messages.error(
            request,
            "Please describe the item's condition when received."
        )
        return redirect("owner_borrow_requests")

    if len(condition) > 500:
        messages.error(
            request,
            "The condition description cannot exceed 500 characters."
        )
        return redirect("owner_borrow_requests")

    with transaction.atomic():

        borrowing_transaction = get_object_or_404(
            BorrowingTransaction.objects.select_for_update().select_related(
                "borrow_request__item",
                "borrow_request__borrower",
            ),
            pk=transaction_id,
            borrow_request__item__owner=request.user
        )

        if borrowing_transaction.status != BorrowingTransaction.Status.RETURN_REQUESTED:

            messages.error(
                request,
                "This transaction is not awaiting return confirmation."
            )

        elif not borrowing_transaction.return_requested_at:

            messages.error(
                request,
                "No return request has been recorded for this transaction."
            )

        else:

            borrow_request = borrowing_transaction.borrow_request

            borrowing_transaction.owner_return_condition = condition
            borrowing_transaction.owner_return_confirmed_at = timezone.now()
            borrowing_transaction.status = (
                BorrowingTransaction.Status.COMPLETED
            )

            borrowing_transaction.save(
                update_fields=[
                    "owner_return_condition",
                    "owner_return_confirmed_at",
                    "status",
                    "updated_at",
                ]
            )

            borrow_request.status = BorrowRequest.Status.COMPLETED
            borrow_request.save(
                update_fields=["status", "updated_at"]
            )

            Notification.objects.create(
                recipient=borrow_request.borrower,
                message=(
                    f"The owner has confirmed the return of "
                    f"{borrow_request.item.name}. Your borrowing "
                    f"transaction is complete."
                ),
                notification_type=Notification.NotificationType.RETURN,
                related_borrow_request=borrow_request
            )

            Notification.objects.create(
                recipient=borrow_request.item.owner,
                message=(
                    f"The return of {borrow_request.item.name} "
                    f"has been successfully completed."
                ),
                notification_type=Notification.NotificationType.RETURN,
                related_borrow_request=borrow_request
            )

            messages.success(
                request,
                "Item return confirmed. The borrowing transaction is complete."
            )

    return redirect("owner_borrow_requests")