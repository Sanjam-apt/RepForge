
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    Exercise,
    WorkoutSession,
    WorkoutSet,
)


class WorkoutCompletionTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="lifter1",
            password="StrongPass2026!",
        )

        self.other_user = User.objects.create_user(
            username="lifter2",
            password="StrongPass2026!",
        )

        self.session = WorkoutSession.objects.create(
            user=self.user,
            title="Push Day",
        )

        self.other_session = WorkoutSession.objects.create(
            user=self.other_user,
            title="Private Workout",
        )

        self.exercise = Exercise.objects.create(
            user=self.user,
            name="Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

        self.finish_url = reverse(
            "session_finish",
            args=[self.session.pk],
        )

        self.detail_url = reverse(
            "session_detail",
            args=[self.session.pk],
        )

        self.client.force_login(self.user)

    def test_finish_own_workout(self):
        response = self.client.post(self.finish_url)

        self.assertRedirects(
            response,
            self.detail_url,
        )

        self.session.refresh_from_db()

        self.assertIsNotNone(
            self.session.completed_at
        )

        self.assertGreaterEqual(
            self.session.completed_at,
            self.session.started_at,
        )

    def test_finishing_requires_post(self):
        response = self.client.get(self.finish_url)

        self.assertEqual(response.status_code, 405)

        self.session.refresh_from_db()
        self.assertIsNone(self.session.completed_at)

    def test_finishing_requires_login(self):
        self.client.logout()

        response = self.client.post(self.finish_url)

        self.assertEqual(response.status_code, 302)

        self.session.refresh_from_db()
        self.assertIsNone(self.session.completed_at)

    def test_cannot_finish_other_users_workout(self):
        url = reverse(
            "session_finish",
            args=[self.other_session.pk],
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 404)

        self.other_session.refresh_from_db()
        self.assertIsNone(
            self.other_session.completed_at
        )

    def test_finishing_twice_preserves_first_time(self):
        self.client.post(self.finish_url)

        self.session.refresh_from_db()
        first_finish = self.session.completed_at

        response = self.client.post(self.finish_url)

        self.assertRedirects(
            response,
            self.detail_url,
        )

        self.session.refresh_from_db()

        self.assertEqual(
            self.session.completed_at,
            first_finish,
        )

    def test_cannot_finish_before_start_time(self):
        self.session.started_at = (
            timezone.now() + timedelta(hours=1)
        )

        self.session.save(
            update_fields=["started_at"]
        )

        response = self.client.post(self.finish_url)

        self.assertEqual(response.status_code, 409)

        self.session.refresh_from_db()
        self.assertIsNone(self.session.completed_at)

    def test_active_detail_shows_finish_button(self):
        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Finish Workout",
        )
        self.assertContains(
            response,
            "Log New Set",
        )

    def test_completed_detail_hides_editing(self):
        self.client.post(self.finish_url)

        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Duration")
        self.assertContains(response, "Sets Logged")
        self.assertNotContains(
            response,
            "Finish Workout",
        )
        self.assertNotContains(
            response,
            "Log New Set",
        )

    def test_history_separates_workouts(self):
        completed = WorkoutSession.objects.create(
            user=self.user,
            title="Completed Pull Day",
            started_at=(
                timezone.now()
                - timedelta(minutes=60)
            ),
        )

        completed.completed_at = timezone.now()
        completed.save()

        response = self.client.get(
            reverse("session_list")
        )

        self.assertContains(
            response,
            "Continue Workout",
        )
        self.assertContains(
            response,
            "View Summary",
        )
        self.assertContains(
            response,
            "Completed Pull Day",
        )

    def test_history_excludes_other_users(self):
        response = self.client.get(
            reverse("session_list")
        )

        self.assertContains(response, "Push Day")
        self.assertNotContains(
            response,
            "Private Workout",
        )

    def test_duration_calculation(self):
        self.session.started_at = (
            timezone.now()
            - timedelta(hours=1, minutes=15)
        )

        self.session.save(
            update_fields=["started_at"]
        )

        self.client.post(self.finish_url)

        response = self.client.get(self.detail_url)

        self.assertContains(response, "1h 15m")

    def test_completed_workout_rejects_new_sets(self):
        self.client.post(self.finish_url)

        response = self.client.post(
            reverse(
                "set_create",
                args=[self.session.pk],
            ),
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

