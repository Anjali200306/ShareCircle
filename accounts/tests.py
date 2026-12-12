
from django.db import IntegrityError, transaction
from django.test import TestCase

from .forms import RegisterForm
from .models import User


class RegistrationValidationTests(TestCase):

    def test_valid_registration_is_accepted(self):
        form = RegisterForm(data={
            "username": "anjali_test",
            "email": "anjali@example.com",
            "phone_number": "9876543210",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!"
        })

        self.assertTrue(form.is_valid(), form.errors)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(
            username="existing_user",
            email="existing@example.com",
            password="StrongPass123!"
        )

        form = RegisterForm(data={
            "username": "new_user",
            "email": "existing@example.com",
            "phone_number": "9876543210",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!"
        })

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_duplicate_email_with_different_case_is_rejected(self):
        User.objects.create_user(
            username="existing_user",
            email="existing@example.com",
            password="StrongPass123!"
        )

        form = RegisterForm(data={
            "username": "new_user",
            "email": "EXISTING@EXAMPLE.COM",
            "phone_number": "9876543210",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!"
        })

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_email_is_converted_to_lowercase(self):
        form = RegisterForm(data={
            "username": "anjali_test",
            "email": "ANJALI@EXAMPLE.COM",
            "phone_number": "9876543210",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!"
        })

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(
            form.cleaned_data["email"],
            "anjali@example.com"
        )

    def test_valid_indian_phone_number_is_accepted(self):
        form = RegisterForm(data={
            "username": "anjali_test",
            "email": "anjali@example.com",
            "phone_number": "9876543210",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!"
        })

        self.assertTrue(form.is_valid(), form.errors)

    def test_valid_international_phone_number_is_accepted(self):
        form = RegisterForm(data={
            "username": "anjali_test",
            "email": "anjali@example.com",
            "phone_number": "+919876543210",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!"
        })

        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_phone_number_is_rejected(self):
        form = RegisterForm(data={
            "username": "anjali_test",
            "email": "anjali@example.com",
            "phone_number": "98765abc10",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!"
        })

        self.assertFalse(form.is_valid())
        self.assertIn("phone_number", form.errors)

    def test_empty_phone_number_is_accepted(self):
        form = RegisterForm(data={
            "username": "anjali_test",
            "email": "anjali@example.com",
            "phone_number": "",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!"
        })

        self.assertTrue(form.is_valid(), form.errors)

    def test_whitespace_only_username_is_rejected(self):
        form = RegisterForm(data={
            "username": "   ",
            "email": "anjali@example.com",
            "phone_number": "9876543210",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!"
        })

        self.assertFalse(form.is_valid())
        self.assertIn("username", form.errors)

    def test_database_rejects_case_insensitive_duplicate_emails(self):

        User.objects.create_user(
            username="email_test_one",
            email="uniquecheck@example.com",
            password="StrongPass123!"
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    username="email_test_two",
                    email="UNIQUECHECK@EXAMPLE.COM",
                    password="StrongPass123!"
                )
