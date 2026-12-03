from django.test import SimpleTestCase

from accounts.forms import EmailLoginForm


class EmailLoginFormTests(SimpleTestCase):
    def test_email_is_trimmed_and_normalized_to_lowercase(self):
        form = EmailLoginForm({"email": "  Person@Example.COM  ", "password": "secret"})

        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["email"], "person@example.com")

    def test_blank_email_is_rejected(self):
        form = EmailLoginForm({"email": "", "password": "secret"})

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_malformed_email_is_rejected(self):
        form = EmailLoginForm({"email": "not-an-email", "password": "secret"})

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_blank_password_is_rejected(self):
        form = EmailLoginForm({"email": "person@example.com", "password": ""})

        self.assertFalse(form.is_valid())
        self.assertIn("password", form.errors)
