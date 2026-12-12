
from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from communities.models import Community, Membership
from items.models import (
    Category,
    Item,
    ItemCommunity,
    BorrowRequest,
    BorrowingTransaction,
)
from notifications.models import Notification


class ItemVisibilityTests(TestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username="testowner",
            email="owner@test.com",
            password="TestPass123!"
        )

        self.approved_member = User.objects.create_user(
            username="approvedmember",
            email="approved@test.com",
            password="TestPass123!"
        )

        self.pending_member = User.objects.create_user(
            username="pendingmember",
            email="pending@test.com",
            password="TestPass123!"
        )

        self.unrelated_member = User.objects.create_user(
            username="unrelatedmember",
            email="unrelated@test.com",
            password="TestPass123!"
        )

        self.community = Community.objects.create(
            name="Test Community",
            description="Community for testing item visibility",
            location="Pune",
            created_by=self.owner
        )

        self.other_community = Community.objects.create(
            name="Other Community",
            description="Another testing community",
            location="Pune",
            created_by=self.owner
        )

        Membership.objects.create(
            user=self.owner,
            community=self.community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.OWNER
        )

        Membership.objects.create(
            user=self.owner,
            community=self.other_community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.OWNER
        )

        Membership.objects.create(
            user=self.approved_member,
            community=self.community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.MEMBER
        )

        Membership.objects.create(
            user=self.pending_member,
            community=self.community,
            status=Membership.Status.PENDING,
            role=Membership.Role.MEMBER
        )

        Membership.objects.create(
            user=self.unrelated_member,
            community=self.other_community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.MEMBER
        )

        self.category = Category.objects.create(
            name="Test Books",
            slug="test-books",
            description="Books used for testing"
        )

        self.item = Item.objects.create(
            owner=self.owner,
            category=self.category,
            name="Test Book",
            description="A book for testing item visibility.",
            condition=Item.Condition.GOOD,
            max_lending_days=7,
            status=Item.Status.ACTIVE
        )

        ItemCommunity.objects.create(
            item=self.item,
            community=self.community,
            status=ItemCommunity.ListingStatus.ACTIVE
        )

    def test_owner_can_view_own_item(self):
        self.client.force_login(self.owner)

        response = self.client.get(
            reverse("item_detail", args=[self.item.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Book")

    def test_approved_member_can_view_item(self):
        self.client.force_login(self.approved_member)

        response = self.client.get(
            reverse("item_detail", args=[self.item.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Book")

    def test_pending_member_cannot_view_item(self):
        self.client.force_login(self.pending_member)

        response = self.client.get(
            reverse("item_detail", args=[self.item.id])
        )

        self.assertEqual(response.status_code, 404)

    def test_unrelated_member_cannot_view_item(self):
        self.client.force_login(self.unrelated_member)

        response = self.client.get(
            reverse("item_detail", args=[self.item.id])
        )

        self.assertEqual(response.status_code, 404)

    def test_logged_out_user_cannot_view_item(self):
        response = self.client.get(
            reverse("item_detail", args=[self.item.id])
        )

        self.assertEqual(response.status_code, 302)

    def test_browse_items_visibility(self):
        self.client.force_login(self.approved_member)

        response = self.client.get(reverse("browse_items"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Book")

        self.client.force_login(self.pending_member)

        response = self.client.get(reverse("browse_items"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Test Book")

        self.client.force_login(self.unrelated_member)

        response = self.client.get(reverse("browse_items"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Test Book")


class CancelApprovedRequestTests(TestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username="cancelowner",
            email="cancelowner@test.com",
            password="TestPass123!"
        )

        self.borrower = User.objects.create_user(
            username="cancelborrower",
            email="cancelborrower@test.com",
            password="TestPass123!"
        )

        self.community = Community.objects.create(
            name="Cancellation Test Community",
            description="Community for cancellation tests",
            location="Pune",
            created_by=self.owner
        )

        Membership.objects.create(
            user=self.owner,
            community=self.community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.OWNER
        )

        Membership.objects.create(
            user=self.borrower,
            community=self.community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.MEMBER
        )

        self.category = Category.objects.create(
            name="Cancellation Test Category",
            slug="cancellation-test-category"
        )

        self.item = Item.objects.create(
            owner=self.owner,
            category=self.category,
            name="Cancellation Test Drill",
            description="Item used for cancellation testing.",
            condition=Item.Condition.GOOD,
            max_lending_days=7,
            status=Item.Status.ACTIVE
        )

        ItemCommunity.objects.create(
            item=self.item,
            community=self.community,
            status=ItemCommunity.ListingStatus.ACTIVE
        )

        self.borrow_request = BorrowRequest.objects.create(
            borrower=self.borrower,
            item=self.item,
            community=self.community,
            start_date=date.today() + timedelta(days=1),
            end_date=date.today() + timedelta(days=3),
            purpose="Testing cancellation",
            status=BorrowRequest.Status.APPROVED
        )

        self.cancel_url = reverse(
            "cancel_approved_request",
            args=[self.borrow_request.id]
        )

    def test_owner_can_cancel_approved_request(self):
        self.client.force_login(self.owner)

        response = self.client.post(self.cancel_url)

        self.assertEqual(response.status_code, 302)

        self.borrow_request.refresh_from_db()

        self.assertEqual(
            self.borrow_request.status,
            BorrowRequest.Status.CANCELLED
        )

        self.assertTrue(
            BorrowRequest.objects.filter(
                pk=self.borrow_request.pk
            ).exists()
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.borrower,
                related_borrow_request=self.borrow_request,
                notification_type=(
                    Notification.NotificationType.REQUEST_CANCELLED
                )
            ).exists()
        )

    def test_borrower_cannot_cancel_approved_request(self):
        self.client.force_login(self.borrower)

        response = self.client.post(self.cancel_url)

        self.assertEqual(response.status_code, 404)

        self.borrow_request.refresh_from_db()

        self.assertEqual(
            self.borrow_request.status,
            BorrowRequest.Status.APPROVED
        )

    def test_owner_cannot_cancel_after_handover_confirmation(self):
        handover = BorrowingTransaction.objects.create(
            borrow_request=self.borrow_request,
            status=BorrowingTransaction.Status.HANDOVER_PENDING,
            owner_handover_confirmed_at=timezone.now()
        )

        self.client.force_login(self.owner)

        response = self.client.post(self.cancel_url)

        self.assertEqual(response.status_code, 302)

        self.borrow_request.refresh_from_db()
        handover.refresh_from_db()

        self.assertEqual(
            self.borrow_request.status,
            BorrowRequest.Status.APPROVED
        )

        self.assertEqual(
            handover.status,
            BorrowingTransaction.Status.HANDOVER_PENDING
        )

        self.assertFalse(
            Notification.objects.filter(
                related_borrow_request=self.borrow_request,
                notification_type=(
                    Notification.NotificationType.REQUEST_CANCELLED
                )
            ).exists()
        )

    def test_unused_handover_transaction_is_deleted(self):
        handover = BorrowingTransaction.objects.create(
            borrow_request=self.borrow_request,
            status=BorrowingTransaction.Status.HANDOVER_PENDING
        )

        self.client.force_login(self.owner)

        response = self.client.post(self.cancel_url)

        self.assertEqual(response.status_code, 302)

        self.borrow_request.refresh_from_db()

        self.assertEqual(
            self.borrow_request.status,
            BorrowRequest.Status.CANCELLED
        )

        self.assertFalse(
            BorrowingTransaction.objects.filter(
                pk=handover.pk
            ).exists()
        )

        self.assertTrue(
            BorrowRequest.objects.filter(
                pk=self.borrow_request.pk
            ).exists()
        )


# --------------------------------------------------
# DATE-BASED ITEM AVAILABILITY TESTS
# --------------------------------------------------

class DateBasedAvailabilityTests(TestCase):

    def setUp(self):

        self.owner = User.objects.create_user(
            username="availabilityowner",
            email="availabilityowner@test.com",
            password="TestPass123!"
        )

        self.borrower = User.objects.create_user(
            username="availabilityborrower",
            email="availabilityborrower@test.com",
            password="TestPass123!"
        )

        self.second_borrower = User.objects.create_user(
            username="secondborrower",
            email="secondborrower@test.com",
            password="TestPass123!"
        )

        self.community = Community.objects.create(
            name="Availability Test Community",
            description="Community for availability testing",
            location="Pune",
            created_by=self.owner
        )

        Membership.objects.create(
            user=self.owner,
            community=self.community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.OWNER
        )

        Membership.objects.create(
            user=self.borrower,
            community=self.community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.MEMBER
        )

        Membership.objects.create(
            user=self.second_borrower,
            community=self.community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.MEMBER
        )

        self.category = Category.objects.create(
            name="Availability Test Category",
            slug="availability-test-category"
        )

        self.item = Item.objects.create(
            owner=self.owner,
            category=self.category,
            name="Availability Test Drill",
            description="Drill used for availability testing.",
            condition=Item.Condition.GOOD,
            max_lending_days=7,
            status=Item.Status.ACTIVE
        )

        ItemCommunity.objects.create(
            item=self.item,
            community=self.community,
            status=ItemCommunity.ListingStatus.ACTIVE
        )

        self.base_date = date.today() + timedelta(days=10)

    def create_borrow_request(
        self,
        borrower=None,
        start_date=None,
        end_date=None,
        status=None
    ):

        return BorrowRequest.objects.create(
            borrower=borrower or self.borrower,
            item=self.item,
            community=self.community,
            start_date=start_date or self.base_date,
            end_date=end_date or (
                self.base_date + timedelta(days=2)
            ),
            purpose="Availability testing",
            status=status or BorrowRequest.Status.PENDING
        )

    def submit_request(self, borrower, start_date, end_date):

        self.client.force_login(borrower)

        return self.client.post(
            reverse("create_borrow_request", args=[self.item.id]),
            {
                "community": self.community.id,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "purpose": "Testing item availability",
            }
        )

    # TEST 11: Overlapping pending request blocks a new request

    def test_overlapping_pending_request_is_blocked(self):

        self.create_borrow_request(
            start_date=self.base_date,
            end_date=self.base_date + timedelta(days=2),
            status=BorrowRequest.Status.PENDING
        )

        response = self.submit_request(
            self.second_borrower,
            self.base_date + timedelta(days=1),
            self.base_date + timedelta(days=3)
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            BorrowRequest.objects.filter(
                item=self.item
            ).count(),
            1
        )

    # TEST 12: Non-overlapping pending request is allowed

    def test_non_overlapping_pending_request_is_allowed(self):

        self.create_borrow_request(
            start_date=self.base_date,
            end_date=self.base_date + timedelta(days=2),
            status=BorrowRequest.Status.PENDING
        )

        response = self.submit_request(
            self.second_borrower,
            self.base_date + timedelta(days=3),
            self.base_date + timedelta(days=5)
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            BorrowRequest.objects.filter(
                item=self.item,
                borrower=self.second_borrower,
                status=BorrowRequest.Status.PENDING
            ).count(),
            1
        )

    # TEST 13: Overlapping approved request blocks a new request

    def test_overlapping_approved_request_is_blocked(self):

        self.create_borrow_request(
            start_date=self.base_date,
            end_date=self.base_date + timedelta(days=2),
            status=BorrowRequest.Status.APPROVED
        )

        response = self.submit_request(
            self.second_borrower,
            self.base_date + timedelta(days=1),
            self.base_date + timedelta(days=3)
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            BorrowRequest.objects.filter(
                item=self.item
            ).count(),
            1
        )

    # TEST 14: Completed request releases its dates

    def test_completed_request_releases_dates(self):

        self.create_borrow_request(
            start_date=self.base_date,
            end_date=self.base_date + timedelta(days=2),
            status=BorrowRequest.Status.COMPLETED
        )

        response = self.submit_request(
            self.second_borrower,
            self.base_date,
            self.base_date + timedelta(days=2)
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            BorrowRequest.objects.filter(
                item=self.item,
                borrower=self.second_borrower,
                status=BorrowRequest.Status.PENDING
            ).exists()
        )

    # TEST 15: Rejected request releases its dates

    def test_rejected_request_releases_dates(self):

        self.create_borrow_request(
            start_date=self.base_date,
            end_date=self.base_date + timedelta(days=2),
            status=BorrowRequest.Status.REJECTED
        )

        response = self.submit_request(
            self.second_borrower,
            self.base_date,
            self.base_date + timedelta(days=2)
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            BorrowRequest.objects.filter(
                item=self.item,
                borrower=self.second_borrower,
                status=BorrowRequest.Status.PENDING
            ).exists()
        )

    # TEST 16: Cancelled request releases its dates

    def test_cancelled_request_releases_dates(self):

        self.create_borrow_request(
            start_date=self.base_date,
            end_date=self.base_date + timedelta(days=2),
            status=BorrowRequest.Status.CANCELLED
        )

        response = self.submit_request(
            self.second_borrower,
            self.base_date,
            self.base_date + timedelta(days=2)
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            BorrowRequest.objects.filter(
                item=self.item,
                borrower=self.second_borrower,
                status=BorrowRequest.Status.PENDING
            ).exists()
        )

    # TEST 17: Active borrowing transaction reserves its dates

    def test_active_borrowing_reserves_dates(self):

        approved_request = self.create_borrow_request(
            start_date=self.base_date,
            end_date=self.base_date + timedelta(days=2),
            status=BorrowRequest.Status.APPROVED
        )

        BorrowingTransaction.objects.create(
            borrow_request=approved_request,
            status=BorrowingTransaction.Status.ACTIVE
        )

        response = self.submit_request(
            self.second_borrower,
            self.base_date,
            self.base_date + timedelta(days=2)
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            BorrowRequest.objects.filter(
                item=self.item
            ).count(),
            1
        )

    # TEST 18: Reserved item remains visible in Browse Items

    def test_reserved_item_remains_visible_in_browse(self):

        approved_request = self.create_borrow_request(
            start_date=self.base_date,
            end_date=self.base_date + timedelta(days=2),
            status=BorrowRequest.Status.APPROVED
        )

        BorrowingTransaction.objects.create(
            borrow_request=approved_request,
            status=BorrowingTransaction.Status.HANDOVER_PENDING
        )

        self.client.force_login(self.second_borrower)

        response = self.client.get(reverse("browse_items"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Availability Test Drill")

    # TEST 19: Two overlapping pending requests cannot both be approved

    def test_two_overlapping_requests_cannot_both_be_approved(self):

        first_request = self.create_borrow_request(
            borrower=self.borrower,
            start_date=self.base_date,
            end_date=self.base_date + timedelta(days=2),
            status=BorrowRequest.Status.PENDING
        )

        second_request = self.create_borrow_request(
            borrower=self.second_borrower,
            start_date=self.base_date + timedelta(days=1),
            end_date=self.base_date + timedelta(days=3),
            status=BorrowRequest.Status.PENDING
        )

        self.client.force_login(self.owner)

        first_response = self.client.post(
            reverse(
                "approve_borrow_request",
                args=[first_request.id]
            )
        )

        self.assertEqual(first_response.status_code, 302)

        first_request.refresh_from_db()

        self.assertEqual(
            first_request.status,
            BorrowRequest.Status.APPROVED
        )

        second_response = self.client.post(
            reverse(
                "approve_borrow_request",
                args=[second_request.id]
            )
        )

        self.assertEqual(second_response.status_code, 302)

        second_request.refresh_from_db()

        self.assertEqual(
            second_request.status,
            BorrowRequest.Status.PENDING
        )

        self.assertFalse(
            BorrowingTransaction.objects.filter(
                borrow_request=second_request
            ).exists()
        )
