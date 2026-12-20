
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class AuthenticationTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.username = "testlifter"
        cls.password = "StrongGymPass2026!"

        cls.user = get_user_model().objects.create_user(
            username=cls.username,
            password=cls.password,
        )

    def test_registration_page_loads(self):
        response = self.client.get(reverse("register"))
        self.assertEqual(response.status_code, 200)

    def test_registration_creates_and_logs_in_user(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "newlifter",
                "password1": "NewStrongPass2026!",
                "password2": "NewStrongPass2026!",
            },
        )

        self.assertRedirects(response, reverse("dashboard"))
        self.assertTrue(
            get_user_model().objects.filter(
                username="newlifter"
            ).exists()
        )
        self.assertIn("_auth_user_id", self.client.session)

    def test_registration_rejects_password_mismatch(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "newlifter",
                "password1": "NewStrongPass2026!",
                "password2": "DifferentPass2026!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            get_user_model().objects.filter(
                username="newlifter"
            ).exists()
        )

    def test_login_page_loads(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)

    def test_valid_login(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": self.username,
                "password": self.password,
            },
        )

        self.assertRedirects(response, reverse("dashboard"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_invalid_login(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": self.username,
                "password": "wrongpassword",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("dashboard")}'
        )

    def test_authenticated_user_can_view_dashboard(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.username)

    def test_logout_using_post(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_rejects_get_request(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("logout"))

        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

