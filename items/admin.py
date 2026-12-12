
from django.contrib import admin

from .models import (
    Category,
    Item,
    ItemCommunity,
    BorrowRequest,
    BorrowingTransaction,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active")
    search_fields = ("name",)
    list_filter = ("is_active",)


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "owner",
        "category",
        "condition",
        "status",
        "created_at",
    )
    search_fields = ("name", "description", "owner__username")
    list_filter = ("status", "condition", "category")


@admin.register(ItemCommunity)
class ItemCommunityAdmin(admin.ModelAdmin):
    list_display = ("item", "community", "status", "created_at")
    search_fields = ("item__name", "community__name")
    list_filter = ("status",)


@admin.register(BorrowRequest)
class BorrowRequestAdmin(admin.ModelAdmin):
    list_display = (
        "item",
        "borrower",
        "community",
        "start_date",
        "end_date",
        "status",
        "created_at",
    )
    search_fields = (
        "item__name",
        "borrower__username",
        "community__name",
    )
    list_filter = ("status", "created_at")
    readonly_fields = ("created_at", "updated_at")


@admin.register(BorrowingTransaction)
class BorrowingTransactionAdmin(admin.ModelAdmin):
    list_display = (
        "borrow_request",
        "status",
        "owner_handover_confirmed_at",
        "borrower_handover_confirmed_at",
        "return_requested_at",
        "owner_return_confirmed_at",
        "created_at",
    )

    search_fields = (
        "borrow_request__item__name",
        "borrow_request__borrower__username",
    )

    list_filter = ("status", "created_at")

    readonly_fields = (
        "created_at",
        "updated_at",
    )
