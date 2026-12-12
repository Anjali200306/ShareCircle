
from django.conf import settings
from django.db import models
from django.utils import timezone

class Notification(models.Model):

    class NotificationType(models.TextChoices):
        BORROW_REQUEST = "BORROW_REQUEST", "New Borrowing Request"
        REQUEST_APPROVED = "REQUEST_APPROVED", "Request Approved"
        REQUEST_REJECTED = "REQUEST_REJECTED", "Request Rejected"
        REQUEST_CANCELLED = "REQUEST_CANCELLED", "Request Cancelled"
        HANDOVER = "HANDOVER", "Handover Update"
        RETURN = "RETURN", "Return Update"
        REMINDER = "REMINDER", "Reminder"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications"
    )

    message = models.CharField(max_length=255)

    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices
    )

    related_borrow_request = models.ForeignKey(
        "items.BorrowRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications"
    )

    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.recipient.username} - {self.message}"


class ReminderLog(models.Model):

    class ReminderType(models.TextChoices):
        DUE_SOON = "DUE_SOON", "Due Soon"
        OVERDUE = "OVERDUE", "Overdue"

    borrow_request = models.ForeignKey(
        "items.BorrowRequest",
        on_delete=models.CASCADE,
        related_name="reminder_logs"
    )

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reminder_logs"
    )

    reminder_type = models.CharField(
        max_length=20,
        choices=ReminderType.choices
    )

    reminder_date = models.DateField(
        default=timezone.localdate
    )

    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "borrow_request",
                    "recipient",
                    "reminder_type",
                    "reminder_date"
                ],
                name="unique_borrowing_reminder_per_recipient_date"
            )
        ]

    def __str__(self):
        return (
            f"{self.reminder_type} - "
            f"{self.borrow_request} - "
            f"{self.recipient.username} - "
            f"{self.reminder_date}"
        )
