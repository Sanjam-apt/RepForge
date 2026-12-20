
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import (
    Exercise,
    WorkoutSession,
    WorkoutSet,
)


class SecurityAuditTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="securelifter",
            password="StrongPass2026!",
        )

        self.other_user = User.objects.create_user(
            username="anotherlifter",
            password="StrongPass2026!",
        )

        self.exercise = Exercise.objects.create(
            user=self.user,
            name="Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

        self.session = WorkoutSession.objects.create(
            user=self.user,
            title="Push Day",
        )

        self.other_session = WorkoutSession.objects.create(
            user=self.other_user,
            title="Private Workout",
        )

        self.finish_url = reverse(
            "session_finish",
            args=[self.session.pk],
        )

        self.detail_url = reverse(
            "session_detail",
            args=[self.session.pk],
        )

        self.csrf_client = Client(
            enforce_csrf_checks=True
        )

        self.csrf_client.force_login(self.user)

    def get_csrf_token(self):
        response = self.csrf_client.get(
            self.detail_url
        )

        self.assertEqual(response.status_code, 200)

        return self.csrf_client.cookies[
            "csrftoken"
        ].value

    def test_finish_without_csrf_is_rejected(self):
        response = self.csrf_client.post(
            self.finish_url
        )

        self.assertEqual(response.status_code, 403)

        self.session.refresh_from_db()

        self.assertIsNone(
            self.session.completed_at
        )

    def test_set_creation_without_csrf_is_rejected(self):
        url = reverse(
            "set_create",
            args=[self.session.pk],
        )

        response = self.csrf_client.post(
            url,
            {
                "exercise": self.exercise.pk,
                "weight_kg": "60.00",
                "reps": "10",
            },
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(
            WorkoutSet.objects.count(),
            0,
        )

    def test_valid_csrf_allows_finishing_workout(self):
        token = self.get_csrf_token()

        response = self.csrf_client.post(
            self.finish_url,
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertRedirects(
            response,
            self.detail_url,
        )

        self.session.refresh_from_db()

        self.assertIsNotNone(
            self.session.completed_at
        )

    def test_csrf_does_not_bypass_ownership(self):
        token = self.get_csrf_token()

        private_url = reverse(
            "session_finish",
            args=[self.other_session.pk],
        )

        response = self.csrf_client.post(
            private_url,
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(response.status_code, 404)

        self.other_session.refresh_from_db()

        self.assertIsNone(
            self.other_session.completed_at
        )
