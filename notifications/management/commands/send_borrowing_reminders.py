
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import IntegrityError, transaction
from django.utils import timezone

from items.models import BorrowingTransaction
from notifications.models import Notification, ReminderLog


class Command(BaseCommand):

    help = "Send due-soon and recurring overdue borrowing reminders."

    def handle(self, *args, **options):

        today = timezone.localdate()

        due_soon_date = today + timedelta(days=2)

        due_soon_count = 0
        overdue_count = 0

        transactions = (
            BorrowingTransaction.objects
            .filter(
                status=BorrowingTransaction.Status.ACTIVE
            )
            .select_related(
                "borrow_request__borrower",
                "borrow_request__item__owner"
            )
        )

        for borrowing_transaction in transactions:

            borrow_request = borrowing_transaction.borrow_request

            item = borrow_request.item

            borrower = borrow_request.borrower

            owner = item.owner

            end_date = borrow_request.end_date

            reminder_type = None

            if end_date == due_soon_date:

                reminder_type = ReminderLog.ReminderType.DUE_SOON

                message = (
                    f"Reminder: Please return {item.name} "
                    f"by {end_date.strftime('%d %b %Y')}."
                )

            elif end_date < today:

                overdue_days = (today - end_date).days

                # Send on overdue days 1, 4, 7, 10, etc.
                if (overdue_days - 1) % 3 != 0:
                    continue

                reminder_type = ReminderLog.ReminderType.OVERDUE

                message = (
                    f"Overdue: {item.name} was due on "
                    f"{end_date.strftime('%d %b %Y')}. "
                    f"Please arrange its return."
                )

            else:

                continue

            recipients = [borrower, owner]

            for recipient in recipients:

                try:

                    with transaction.atomic():

                        ReminderLog.objects.create(
                            borrow_request=borrow_request,
                            recipient=recipient,
                            reminder_type=reminder_type,
                            reminder_date=today
                        )

                        Notification.objects.create(
                            recipient=recipient,
                            message=message,
                            notification_type=(
                                Notification.NotificationType.REMINDER
                            ),
                            related_borrow_request=borrow_request
                        )

                    if reminder_type == ReminderLog.ReminderType.DUE_SOON:
                        due_soon_count += 1

                    elif reminder_type == ReminderLog.ReminderType.OVERDUE:
                        overdue_count += 1

                except IntegrityError:

                    # A reminder for this recipient, request,
                    # type and date already exists.
                    continue

        self.stdout.write(
            self.style.SUCCESS(
                "Borrowing reminder process completed."
            )
        )

        self.stdout.write(
            f"Due-soon notifications created: {due_soon_count}"
        )

        self.stdout.write(
            f"Overdue notifications created: {overdue_count}"
        )
