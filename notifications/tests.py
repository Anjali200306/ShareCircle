
from datetime import date, timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from accounts.models import User
from communities.models import Community
from items.models import (
    Category,
    Item,
    BorrowRequest,
    BorrowingTransaction,
)
from notifications.models import Notification, ReminderLog


class BorrowingReminderTests(TestCase):

    def setUp(self):

        self.owner = User.objects.create_user(
            username="reminder_owner",
            email="owner@example.com",
            password="TestPassword123!"
        )

        self.borrower = User.objects.create_user(
            username="reminder_borrower",
            email="borrower@example.com",
            password="TestPassword123!"
        )

        self.community = Community.objects.create(
            name="Reminder Test Community",
            location="Pune",
            created_by=self.owner
        )

        self.category = Category.objects.create(
            name="Reminder Test Category",
            slug="reminder-test-category"
        )

        self.item = Item.objects.create(
            owner=self.owner,
            category=self.category,
            name="Reminder Test Cricket Bat",
            description="A cricket bat for reminder testing.",
            max_lending_days=7,
            status=Item.Status.ACTIVE
        )

        self.today = date(2026, 12, 10)

    def create_active_transaction(self, end_date):

        borrow_request = BorrowRequest.objects.create(
            borrower=self.borrower,
            item=self.item,
            community=self.community,
            start_date=end_date - timedelta(days=3),
            end_date=end_date,
            purpose="Testing borrowing reminders",
            status=BorrowRequest.Status.APPROVED
        )

        borrowing_transaction = BorrowingTransaction.objects.create(
            borrow_request=borrow_request,
            status=BorrowingTransaction.Status.ACTIVE
        )

        return borrowing_transaction

    def run_reminder_command(self):

        output = StringIO()

        call_command(
            "send_borrowing_reminders",
            stdout=output
        )

        return output.getvalue()

    @patch(
        "notifications.management.commands.send_borrowing_reminders.timezone.localdate"
    )
    def test_due_soon_reminder_sent_to_borrower_and_owner(
        self,
        mock_localdate
    ):

        mock_localdate.return_value = self.today

        borrowing_transaction = self.create_active_transaction(
            self.today + timedelta(days=2)
        )

        self.run_reminder_command()

        notifications = Notification.objects.filter(
            related_borrow_request=borrowing_transaction.borrow_request,
            notification_type=Notification.NotificationType.REMINDER
        )

        self.assertEqual(notifications.count(), 2)

        self.assertSetEqual(
            set(notifications.values_list("recipient_id", flat=True)),
            {self.owner.id, self.borrower.id}
        )

        self.assertEqual(
            ReminderLog.objects.filter(
                borrow_request=borrowing_transaction.borrow_request,
                reminder_type=ReminderLog.ReminderType.DUE_SOON
            ).count(),
            2
        )

    @patch(
        "notifications.management.commands.send_borrowing_reminders.timezone.localdate"
    )
    def test_overdue_reminder_sent_to_borrower_and_owner(
        self,
        mock_localdate
    ):

        mock_localdate.return_value = self.today

        borrowing_transaction = self.create_active_transaction(
            self.today - timedelta(days=1)
        )

        self.run_reminder_command()

        notifications = Notification.objects.filter(
            related_borrow_request=borrowing_transaction.borrow_request,
            notification_type=Notification.NotificationType.REMINDER
        )

        self.assertEqual(notifications.count(), 2)

        self.assertSetEqual(
            set(notifications.values_list("recipient_id", flat=True)),
            {self.owner.id, self.borrower.id}
        )

        self.assertEqual(
            ReminderLog.objects.filter(
                borrow_request=borrowing_transaction.borrow_request,
                reminder_type=ReminderLog.ReminderType.OVERDUE
            ).count(),
            2
        )

    @patch(
        "notifications.management.commands.send_borrowing_reminders.timezone.localdate"
    )
    def test_running_command_twice_does_not_create_duplicates(
        self,
        mock_localdate
    ):

        mock_localdate.return_value = self.today

        borrowing_transaction = self.create_active_transaction(
            self.today + timedelta(days=2)
        )

        self.run_reminder_command()
        self.run_reminder_command()

        notifications = Notification.objects.filter(
            related_borrow_request=borrowing_transaction.borrow_request,
            notification_type=Notification.NotificationType.REMINDER
        )

        self.assertEqual(notifications.count(), 2)

        self.assertEqual(
            ReminderLog.objects.filter(
                borrow_request=borrowing_transaction.borrow_request
            ).count(),
            2
        )

    @patch(
        "notifications.management.commands.send_borrowing_reminders.timezone.localdate"
    )
    def test_completed_transaction_does_not_receive_reminders(
        self,
        mock_localdate
    ):

        mock_localdate.return_value = self.today

        borrowing_transaction = self.create_active_transaction(
            self.today - timedelta(days=1)
        )

        borrowing_transaction.status = (
            BorrowingTransaction.Status.COMPLETED
        )

        borrowing_transaction.save(update_fields=["status"])

        self.run_reminder_command()

        self.assertEqual(
            Notification.objects.filter(
                related_borrow_request=borrowing_transaction.borrow_request,
                notification_type=Notification.NotificationType.REMINDER
            ).count(),
            0
        )

        self.assertEqual(
            ReminderLog.objects.filter(
                borrow_request=borrowing_transaction.borrow_request
            ).count(),
            0
        )

    @patch(
        "notifications.management.commands.send_borrowing_reminders.timezone.localdate"
    )
    def test_recurring_overdue_reminders_sent_on_days_1_4_and_7(
        self,
        mock_localdate
    ):

        end_date = self.today

        borrowing_transaction = self.create_active_transaction(
            end_date
        )

        # Simulate the command running on overdue days 1 through 7.
        mock_localdate.side_effect = [
            end_date + timedelta(days=day)
            for day in range(1, 8)
        ]

        for day in range(1, 8):
            self.run_reminder_command()

        borrow_request = borrowing_transaction.borrow_request

        reminder_logs = ReminderLog.objects.filter(
            borrow_request=borrow_request,
            reminder_type=ReminderLog.ReminderType.OVERDUE
        ).order_by("reminder_date")

        expected_dates = {
            end_date + timedelta(days=1),
            end_date + timedelta(days=4),
            end_date + timedelta(days=7),
        }

        actual_dates = set(
            reminder_logs.values_list("reminder_date", flat=True)
        )

        # Three reminder dates for each of two recipients.
        self.assertEqual(reminder_logs.count(), 6)
        self.assertSetEqual(actual_dates, expected_dates)

        notifications = Notification.objects.filter(
            related_borrow_request=borrow_request,
            notification_type=Notification.NotificationType.REMINDER
        )

        self.assertEqual(notifications.count(), 6)

        self.assertEqual(
            notifications.filter(recipient=self.borrower).count(),
            3
        )

        self.assertEqual(
            notifications.filter(recipient=self.owner).count(),
            3
        )

    @patch(
        "notifications.management.commands.send_borrowing_reminders.timezone.localdate"
    )
    def test_no_recurring_reminders_on_days_2_3_5_and_6(
        self,
        mock_localdate
    ):

        end_date = self.today

        borrowing_transaction = self.create_active_transaction(
            end_date
        )

        skipped_days = [2, 3, 5, 6]

        mock_localdate.side_effect = [
            end_date + timedelta(days=day)
            for day in skipped_days
        ]

        for day in skipped_days:
            self.run_reminder_command()

        self.assertEqual(
            ReminderLog.objects.filter(
                borrow_request=borrowing_transaction.borrow_request,
                reminder_type=ReminderLog.ReminderType.OVERDUE
            ).count(),
            0
        )

        self.assertEqual(
            Notification.objects.filter(
                related_borrow_request=borrowing_transaction.borrow_request,
                notification_type=Notification.NotificationType.REMINDER
            ).count(),
            0
        )
