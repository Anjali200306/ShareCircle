
from django.urls import path
from . import views


urlpatterns = [

    # --------------------------------------------------
    # ITEM MANAGEMENT
    # --------------------------------------------------

    path(
        "create/",
        views.create_item,
        name="create_item"
    ),

    path(
        "browse/",
        views.browse_items,
        name="browse_items"
    ),

    # Edit and delete an item
    path(
        "<int:item_id>/edit/",
        views.edit_item,
        name="edit_item"
    ),

    path(
        "<int:item_id>/delete/",
        views.delete_item,
        name="delete_item"
    ),

    # --------------------------------------------------
    # OWNER BORROWING REQUESTS DASHBOARD
    # --------------------------------------------------

    path(
        "my-requests/",
        views.owner_borrow_requests,
        name="owner_borrow_requests"
    ),

    # --------------------------------------------------
    # BORROWER DASHBOARD
    # --------------------------------------------------

    path(
        "my-borrowings/",
        views.borrower_borrowings,
        name="borrower_borrowings"
    ),

    # --------------------------------------------------
    # APPROVE, REJECT OR CANCEL BORROWING REQUESTS
    # --------------------------------------------------

    path(
        "requests/<int:request_id>/approve/",
        views.approve_borrow_request,
        name="approve_borrow_request"
    ),

    path(
        "requests/<int:request_id>/reject/",
        views.reject_borrow_request,
        name="reject_borrow_request"
    ),

    path(
        "requests/<int:request_id>/cancel/",
        views.cancel_approved_request,
        name="cancel_approved_request"
    ),

    # --------------------------------------------------
    # HANDOVER CONFIRMATIONS
    # --------------------------------------------------

    path(
        "transactions/<int:transaction_id>/owner-handover/",
        views.confirm_owner_handover,
        name="confirm_owner_handover"
    ),

    path(
        "transactions/<int:transaction_id>/borrower-handover/",
        views.confirm_borrower_handover,
        name="confirm_borrower_handover"
    ),

    # --------------------------------------------------
    # RETURN WORKFLOW
    # --------------------------------------------------

    path(
        "transactions/<int:transaction_id>/initiate-return/",
        views.initiate_return,
        name="initiate_return"
    ),

    path(
        "transactions/<int:transaction_id>/confirm-return/",
        views.confirm_return,
        name="confirm_return"
    ),

    # --------------------------------------------------
    # AVAILABILITY AND BORROWING
    # --------------------------------------------------

    path(
        "<int:item_id>/availability/",
        views.check_item_availability,
        name="check_item_availability"
    ),

    path(
        "<int:item_id>/borrow/",
        views.create_borrow_request,
        name="create_borrow_request"
    ),

    # --------------------------------------------------
    # ITEM DETAILS
    # Keep this general route last.
    # --------------------------------------------------

    path(
        "<int:item_id>/",
        views.item_detail,
        name="item_detail"
    ),

]
