
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    Exercise,
    WorkoutSession,
    WorkoutSet,
)


class WorkoutSetLoggingTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="setlifter",
            password="StrongPass2026!",
        )

        self.other_user = User.objects.create_user(
            username="otherlifter",
            password="StrongPass2026!",
        )

        self.exercise = Exercise.objects.create(
            user=self.user,
            name="Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

        self.other_exercise = Exercise.objects.create(
            user=self.other_user,
            name="Private Squat",
            muscle_group="legs",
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

        self.url = reverse(
            "set_create",
            args=[self.session.pk],
        )

        self.payload = {
            "exercise": self.exercise.pk,
            "weight_kg": "60.00",
            "reps": "10",
        }

        self.client.force_login(self.user)

    def test_detail_shows_set_form(self):
        response = self.client.get(
            reverse(
                "session_detail",
                args=[self.session.pk],
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Log New Set")

    def test_create_first_set(self):
        response = self.client.post(
            self.url,
            self.payload,
        )

        self.assertRedirects(
            response,
            reverse(
                "session_detail",
                args=[self.session.pk],
            ),
        )

        workout_set = WorkoutSet.objects.get()

        self.assertEqual(workout_set.session, self.session)
        self.assertEqual(workout_set.set_number, 1)
        self.assertEqual(workout_set.reps, 10)
        self.assertEqual(
            workout_set.weight_kg,
            Decimal("60.00"),
        )

    def test_set_number_increments(self):
        self.client.post(self.url, self.payload)
        self.client.post(self.url, self.payload)

        numbers = list(
            WorkoutSet.objects.order_by(
                "set_number"
            ).values_list(
                "set_number",
                flat=True,
            )
        )

        self.assertEqual(numbers, [1, 2])

    def test_reject_zero_reps(self):
        payload = {
            **self.payload,
            "reps": "0",
        }

        response = self.client.post(self.url, payload)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(WorkoutSet.objects.count(), 0)

    def test_reject_negative_weight(self):
        payload = {
            **self.payload,
            "weight_kg": "-5.00",
        }

        response = self.client.post(self.url, payload)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(WorkoutSet.objects.count(), 0)

    def test_reject_other_users_exercise(self):
        payload = {
            **self.payload,
            "exercise": self.other_exercise.pk,
        }

        response = self.client.post(self.url, payload)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(WorkoutSet.objects.count(), 0)

    def test_cannot_log_to_other_users_session(self):
        url = reverse(
            "set_create",
            args=[self.other_session.pk],
        )

        response = self.client.post(
            url,
            self.payload,
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(WorkoutSet.objects.count(), 0)

    def test_cannot_log_to_completed_session(self):
        self.session.completed_at = timezone.now()
        self.session.save()

        response = self.client.post(
            self.url,
            self.payload,
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(WorkoutSet.objects.count(), 0)

    def test_login_required(self):
        self.client.logout()

        response = self.client.post(
            self.url,
            self.payload,
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(WorkoutSet.objects.count(), 0)

    def test_get_cannot_create_set(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertEqual(WorkoutSet.objects.count(), 0)

    def test_user_cannot_override_session_or_number(self):
        payload = {
            **self.payload,
            "session": self.other_session.pk,
            "set_number": "99",
        }

        self.client.post(self.url, payload)

        workout_set = WorkoutSet.objects.get()

        self.assertEqual(workout_set.session, self.session)
        self.assertEqual(workout_set.set_number, 1)

    def test_warmup_set(self):
        payload = {
            **self.payload,
            "is_warmup": "on",
        }

        self.client.post(self.url, payload)

        workout_set = WorkoutSet.objects.get()

        self.assertTrue(workout_set.is_warmup)
