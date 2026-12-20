
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import WorkoutSession


class WorkoutSessionTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="gymuser",
            password="StrongPass2026!",
        )

        self.other_user = User.objects.create_user(
            username="othergymuser",
            password="StrongPass2026!",
        )

        self.session = WorkoutSession.objects.create(
            user=self.user,
            title="Push Day",
        )

        self.other_session = WorkoutSession.objects.create(
            user=self.other_user,
            title="Private Pull Day",
        )

        self.client.force_login(self.user)

    def test_session_list_shows_own_workouts(self):
        response = self.client.get(
            reverse("session_list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Push Day")
        self.assertNotContains(
            response, "Private Pull Day"
        )

    def test_create_workout(self):
        response = self.client.post(
            reverse("session_create"),
            {
                "title": "Leg Day",
                "notes": "Heavy squats",
            },
        )

        workout = WorkoutSession.objects.get(
            title="Leg Day"
        )

        self.assertEqual(workout.user, self.user)
        self.assertIsNone(workout.completed_at)

        self.assertRedirects(
            response,
            reverse(
                "session_detail",
                args=[workout.pk],
            ),
        )

    def test_cannot_assign_another_owner(self):
        self.client.post(
            reverse("session_create"),
            {
                "title": "Secure Workout",
                "notes": "",
                "user": self.other_user.pk,
            },
        )

        workout = WorkoutSession.objects.get(
            title="Secure Workout"
        )

        self.assertEqual(workout.user, self.user)

    def test_empty_title_is_rejected(self):
        response = self.client.post(
            reverse("session_create"),
            {
                "title": "   ",
                "notes": "",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            WorkoutSession.objects.filter(
                title=""
            ).exists()
        )

    def test_own_workout_detail(self):
        response = self.client.get(
            reverse(
                "session_detail",
                args=[self.session.pk],
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Push Day")

    def test_cannot_view_other_users_workout(self):
        response = self.client.get(
            reverse(
                "session_detail",
                args=[self.other_session.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_workouts_require_login(self):
        self.client.logout()

        response = self.client.get(
            reverse("session_list")
        )

        self.assertEqual(response.status_code, 302)

    def test_create_requires_login(self):
        self.client.logout()

        response = self.client.post(
            reverse("session_create"),
            {
                "title": "Unauthorized Workout",
                "notes": "",
            },
        )

        self.assertEqual(response.status_code, 302)

        self.assertFalse(
            WorkoutSession.objects.filter(
                title="Unauthorized Workout"
            ).exists()
        )
