
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    fieldsets = UserAdmin.fieldsets + (
        (
            "ShareCircle Information",
            {
                "fields": (
                    "phone_number",
                    "profile_picture",
                    "is_email_verified",
                )
            },
        ),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "ShareCircle Information",
            {
                "fields": (
                    "email",
                    "phone_number",
                    "profile_picture",
                    "is_email_verified",
                )
            },
        ),
    )

    list_display = (
        "username",
        "email",
        "phone_number",
        "is_email_verified",
        "is_staff",
        "is_active",
    )

    search_fields = ("username", "email", "phone_number")
