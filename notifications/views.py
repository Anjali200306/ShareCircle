
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .models import Notification


@login_required
def notification_list(request):
    notifications = Notification.objects.filter(
        recipient=request.user
    ).order_by("-created_at")

    unread_count = notifications.filter(is_read=False).count()

    return render(
        request,
        "notifications/notification_list.html",
        {
            "notifications": notifications,
            "unread_count": unread_count,
        }
    )


@login_required
@require_GET
def unread_notifications(request):
    notifications = Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).order_by("-created_at")[:10]

    unread_count = Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).count()

    notification_data = [
        {
            "id": notification.id,
            "message": notification.message,
            "type": notification.get_notification_type_display(),
            "created_at": notification.created_at.strftime(
                "%d %b %Y, %I:%M %p"
            ),
        }
        for notification in notifications
    ]

    return JsonResponse({
        "unread_count": unread_count,
        "notifications": notification_data,
    })


@login_required
@require_POST
def mark_notification_read(request, notification_id):
    notification = get_object_or_404(
        Notification,
        id=notification_id,
        recipient=request.user
    )

    notification.is_read = True
    notification.save(update_fields=["is_read"])

    return redirect("notification_list")

@login_required
@require_POST
def mark_all_notifications_read(request):

    Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).update(is_read=True)

    return redirect("notification_list")