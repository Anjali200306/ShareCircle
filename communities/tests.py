
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

from .models import Community, Membership
from .forms import CommunityCreateForm, JoinCommunityForm

User = get_user_model()


class CommunityAuthorizationTests(TestCase):

    def setUp(self):

        # Create test users
        self.owner = User.objects.create_user(
            username="test_owner",
            email="owner@test.com",
            password="TestPassword123!"
        )

        self.admin = User.objects.create_user(
            username="test_admin",
            email="admin@test.com",
            password="TestPassword123!"
        )

        self.member = User.objects.create_user(
            username="test_member",
            email="member@test.com",
            password="TestPassword123!"
        )

        self.pending_user = User.objects.create_user(
            username="test_pending",
            email="pending@test.com",
            password="TestPassword123!"
        )

        self.rejected_user = User.objects.create_user(
            username="test_rejected",
            email="rejected@test.com",
            password="TestPassword123!"
        )

        self.other_owner = User.objects.create_user(
            username="other_owner",
            email="otherowner@test.com",
            password="TestPassword123!"
        )

        # Create first community
        self.community = Community.objects.create(
            name="Test Community",
            description="Community for authorization testing",
            location="Navi Mumbai",
            created_by=self.owner
        )

        # Create second community
        self.other_community = Community.objects.create(
            name="Other Test Community",
            description="Another community for testing",
            location="Mumbai",
            created_by=self.other_owner
        )

        # Assign OWNER role
        Membership.objects.create(
            user=self.owner,
            community=self.community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.OWNER
        )

        # Assign ADMIN role
        Membership.objects.create(
            user=self.admin,
            community=self.community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.ADMIN
        )

        # Assign MEMBER role
        Membership.objects.create(
            user=self.member,
            community=self.community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.MEMBER
        )

        # Assign PENDING status
        Membership.objects.create(
            user=self.pending_user,
            community=self.community,
            status=Membership.Status.PENDING,
            role=Membership.Role.MEMBER
        )

        # Assign REJECTED status
        Membership.objects.create(
            user=self.rejected_user,
            community=self.community,
            status=Membership.Status.REJECTED,
            role=Membership.Role.MEMBER
        )

        # Give the other owner ownership of the second community
        Membership.objects.create(
            user=self.other_owner,
            community=self.other_community,
            status=Membership.Status.APPROVED,
            role=Membership.Role.OWNER
        )

        self.management_url = reverse(
            "manage_memberships",
            args=[self.community.id]
        )

    # OWNER ACCESS TEST
    def test_owner_can_manage_memberships(self):

        self.client.force_login(self.owner)

        response = self.client.get(self.management_url)

        self.assertEqual(response.status_code, 200)

    # ADMIN ACCESS TEST
    def test_admin_can_manage_memberships(self):

        self.client.force_login(self.admin)

        response = self.client.get(self.management_url)

        self.assertEqual(response.status_code, 200)

    # APPROVED MEMBER DENIAL TEST
    def test_approved_member_cannot_manage_memberships(self):

        self.client.force_login(self.member)

        response = self.client.get(self.management_url)

        self.assertRedirects(response, reverse("home"))

    # PENDING MEMBER DENIAL TEST
    def test_pending_member_cannot_manage_memberships(self):

        self.client.force_login(self.pending_user)

        response = self.client.get(self.management_url)

        self.assertRedirects(response, reverse("home"))

    # REJECTED MEMBER DENIAL TEST
    def test_rejected_member_cannot_manage_memberships(self):

        self.client.force_login(self.rejected_user)

        response = self.client.get(self.management_url)

        self.assertRedirects(response, reverse("home"))

    # ANONYMOUS USER TEST
    def test_anonymous_user_is_redirected_to_login(self):

        response = self.client.get(self.management_url)

        self.assertRedirects(
            response,
            reverse("login") + "?next=" + self.management_url
        )

    # CROSS-COMMUNITY ACCESS TEST
    def test_user_cannot_manage_another_community(self):

        self.client.force_login(self.member)

        other_community_url = reverse(
            "manage_memberships",
            args=[self.other_community.id]
        )

        response = self.client.get(other_community_url)

        self.assertRedirects(response, reverse("home"))

    # COMMUNITY ROLE MANAGEMENT TESTS

    # OWNER CAN PROMOTE MEMBER TO ADMIN
    def test_owner_can_promote_member_to_admin(self):

        self.client.force_login(self.owner)

        membership = Membership.objects.get(
            user=self.member,
            community=self.community
        )

        url = reverse(
            "change_member_role",
            args=[
                self.community.id,
                membership.id,
                "ADMIN"
            ]
        )

        response = self.client.post(url)

        membership.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(membership.role, Membership.Role.ADMIN)

    # OWNER CAN DEMOTE ADMIN TO MEMBER
    def test_owner_can_demote_admin_to_member(self):

        self.client.force_login(self.owner)

        membership = Membership.objects.get(
            user=self.admin,
            community=self.community
        )

        url = reverse(
            "change_member_role",
            args=[
                self.community.id,
                membership.id,
                "MEMBER"
            ]
        )

        response = self.client.post(url)

        membership.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(membership.role, Membership.Role.MEMBER)

    # ADMIN CANNOT CHANGE MEMBER ROLE
    def test_admin_cannot_change_member_role(self):

        self.client.force_login(self.admin)

        membership = Membership.objects.get(
            user=self.member,
            community=self.community
        )

        url = reverse(
            "change_member_role",
            args=[
                self.community.id,
                membership.id,
                "ADMIN"
            ]
        )

        response = self.client.post(url)

        membership.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(membership.role, Membership.Role.MEMBER)

    # MEMBER CANNOT CHANGE ANOTHER MEMBER ROLE
    def test_member_cannot_change_another_member_role(self):

        self.client.force_login(self.member)

        membership = Membership.objects.get(
            user=self.admin,
            community=self.community
        )

        url = reverse(
            "change_member_role",
            args=[
                self.community.id,
                membership.id,
                "MEMBER"
            ]
        )

        response = self.client.post(url)

        membership.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(membership.role, Membership.Role.ADMIN)

    # OWNER CANNOT CHANGE OWN ROLE
    def test_owner_cannot_change_own_role(self):

        self.client.force_login(self.owner)

        membership = Membership.objects.get(
            user=self.owner,
            community=self.community
        )

        url = reverse(
            "change_member_role",
            args=[
                self.community.id,
                membership.id,
                "MEMBER"
            ]
        )

        response = self.client.post(url)

        membership.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(membership.role, Membership.Role.OWNER)

    # PENDING MEMBER ROLE CANNOT BE CHANGED
    def test_pending_member_role_cannot_be_changed(self):

        self.client.force_login(self.owner)

        membership = Membership.objects.get(
            user=self.pending_user,
            community=self.community
        )

        url = reverse(
            "change_member_role",
            args=[
                self.community.id,
                membership.id,
                "ADMIN"
            ]
        )

        response = self.client.post(url)

        membership.refresh_from_db()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(membership.role, Membership.Role.MEMBER)

    # REJECTED MEMBER ROLE CANNOT BE CHANGED
    def test_rejected_member_role_cannot_be_changed(self):

        self.client.force_login(self.owner)

        membership = Membership.objects.get(
            user=self.rejected_user,
            community=self.community
        )

        url = reverse(
            "change_member_role",
            args=[
                self.community.id,
                membership.id,
                "ADMIN"
            ]
        )

        response = self.client.post(url)

        membership.refresh_from_db()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(membership.role, Membership.Role.MEMBER)

    # MEMBERSHIP FROM ANOTHER COMMUNITY CANNOT BE CHANGED
    def test_owner_cannot_change_membership_from_another_community(self):

        self.client.force_login(self.owner)

        membership = Membership.objects.get(
            user=self.other_owner,
            community=self.other_community
        )

        url = reverse(
            "change_member_role",
            args=[
                self.community.id,
                membership.id,
                "ADMIN"
            ]
        )

        response = self.client.post(url)

        membership.refresh_from_db()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(membership.role, Membership.Role.OWNER)

    # INVALID ROLE IS REJECTED
    def test_invalid_role_is_rejected(self):

        self.client.force_login(self.owner)

        membership = Membership.objects.get(
            user=self.member,
            community=self.community
        )

        url = reverse(
            "change_member_role",
            args=[
                self.community.id,
                membership.id,
                "OWNER"
            ]
        )

        response = self.client.post(url)

        membership.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(membership.role, Membership.Role.MEMBER)

    # GET REQUEST CANNOT CHANGE MEMBER ROLE
    def test_get_request_cannot_change_member_role(self):

        self.client.force_login(self.owner)

        membership = Membership.objects.get(
            user=self.member,
            community=self.community
        )

        url = reverse(
            "change_member_role",
            args=[
                self.community.id,
                membership.id,
                "ADMIN"
            ]
        )

        response = self.client.get(url)

        membership.refresh_from_db()

        self.assertEqual(response.status_code, 405)
        self.assertEqual(membership.role, Membership.Role.MEMBER)


class CommunityFormValidationTests(TestCase):

    def test_valid_community_data_is_accepted(self):
        form = CommunityCreateForm(data={
            "name": "Green Valley Society",
            "description": "A community for residents.",
            "location": "Navi Mumbai"
        })

        self.assertTrue(form.is_valid())

    def test_empty_community_name_is_rejected(self):
        form = CommunityCreateForm(data={
            "name": "   ",
            "description": "Test description",
            "location": "Navi Mumbai"
        })

        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)

    def test_empty_community_location_is_rejected(self):
        form = CommunityCreateForm(data={
            "name": "Test Society",
            "description": "Test description",
            "location": "   "
        })

        self.assertFalse(form.is_valid())
        self.assertIn("location", form.errors)

    def test_community_name_longer_than_150_characters_is_rejected(self):
        form = CommunityCreateForm(data={
            "name": "A" * 151,
            "description": "Test description",
            "location": "Navi Mumbai"
        })

        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)

    def test_valid_invitation_code_is_converted_to_uppercase(self):
        form = JoinCommunityForm(data={
            "invitation_code": "abc123xyz9"
        })

        self.assertTrue(form.is_valid())
        self.assertEqual(
            form.cleaned_data["invitation_code"],
            "ABC123XYZ9"
        )

    def test_invitation_code_with_special_characters_is_rejected(self):
        form = JoinCommunityForm(data={
            "invitation_code": "ABC-123XYZ"
        })

        self.assertFalse(form.is_valid())
        self.assertIn("invitation_code", form.errors)

    def test_invitation_code_with_wrong_length_is_rejected(self):
        form = JoinCommunityForm(data={
            "invitation_code": "ABC123"
        })

        self.assertFalse(form.is_valid())
        self.assertIn("invitation_code", form.errors)
