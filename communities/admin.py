from django.contrib import admin

from .models import Community, Membership


@admin.register(Community)
class CommunityAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "location",
        "created_by",
        "invitation_code",
        "is_active",
        "created_at"
    )

    search_fields = (
        "name",
        "location",
        "invitation_code"
    )

    list_filter = (
        "is_active",
        "created_at"
    )

    readonly_fields = (
        "invitation_code",
        "created_at",
        "updated_at"
    )


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "community",
        "status",
        "joined_at"
    )

    search_fields = (
        "user__username",
        "community__name"
    )

    list_filter = (
        "status",
        "joined_at"
    )

    readonly_fields = (
        "joined_at",
        "updated_at"
    )