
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


class WorkoutSetManagementTests(TestCase):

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

        self.exercise = Exercise.objects.create(
            user=self.user,
            name="Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

        self.other_exercise = Exercise.objects.create(
            user=self.other_user,
            name="Squat",
            muscle_group="legs",
            equipment="barbell",
        )

        self.session = WorkoutSession.objects.create(
            user=self.user,
            title="Push Day",
        )

        self.other_session = WorkoutSession.objects.create(
            user=self.other_user,
            title="Leg Day",
        )

        self.workout_set = WorkoutSet.objects.create(
            session=self.session,
            exercise=self.exercise,
            set_number=1,
            weight_kg=Decimal("60.00"),
            reps=10,
        )

        self.other_set = WorkoutSet.objects.create(
            session=self.other_session,
            exercise=self.other_exercise,
            set_number=1,
            weight_kg=Decimal("80.00"),
            reps=8,
        )

        self.edit_url = reverse(
            "set_edit",
            args=[self.session.pk, self.workout_set.pk],
        )

        self.delete_url = reverse(
            "set_delete",
            args=[self.session.pk, self.workout_set.pk],
        )

        self.client.force_login(self.user)

    def test_edit_page_loads(self):
        response = self.client.get(self.edit_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bench Press")

    def test_edit_updates_set(self):
        response = self.client.post(
            self.edit_url,
            {
                "weight_kg": "67.50",
                "reps": "8",
                "is_warmup": "on",
            },
        )

        self.assertRedirects(
            response,
            reverse(
                "session_detail",
                args=[self.session.pk],
            ),
        )

        self.workout_set.refresh_from_db()

        self.assertEqual(
            self.workout_set.weight_kg,
            Decimal("67.50"),
        )
        self.assertEqual(self.workout_set.reps, 8)
        self.assertTrue(self.workout_set.is_warmup)

    def test_forged_relationship_fields_are_ignored(self):
        self.client.post(
            self.edit_url,
            {
                "weight_kg": "65.00",
                "reps": "8",
                "session": self.other_session.pk,
                "exercise": self.other_exercise.pk,
                "set_number": "99",
            },
        )

        self.workout_set.refresh_from_db()

        self.assertEqual(
            self.workout_set.session,
            self.session,
        )
        self.assertEqual(
            self.workout_set.exercise,
            self.exercise,
        )
        self.assertEqual(
            self.workout_set.set_number,
            1,
        )

    def test_invalid_edit_preserves_set(self):
        response = self.client.post(
            self.edit_url,
            {
                "weight_kg": "-5.00",
                "reps": "0",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.workout_set.refresh_from_db()

        self.assertEqual(
            self.workout_set.weight_kg,
            Decimal("60.00"),
        )
        self.assertEqual(self.workout_set.reps, 10)

    def test_cannot_edit_other_users_set(self):
        url = reverse(
            "set_edit",
            args=[self.other_session.pk, self.other_set.pk],
        )

        response = self.client.post(
            url,
            {
                "weight_kg": "100.00",
                "reps": "10",
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_wrong_session_url_returns_404(self):
        another_session = WorkoutSession.objects.create(
            user=self.user,
            title="Pull Day",
        )

        url = reverse(
            "set_edit",
            args=[another_session.pk, self.workout_set.pk],
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)

    def test_delete_requires_post(self):
        response = self.client.get(self.delete_url)

        self.assertEqual(response.status_code, 405)
        self.assertTrue(
            WorkoutSet.objects.filter(
                pk=self.workout_set.pk
            ).exists()
        )

    def test_delete_own_set(self):
        response = self.client.post(self.delete_url)

        self.assertRedirects(
            response,
            reverse(
                "session_detail",
                args=[self.session.pk],
            ),
        )

        self.assertFalse(
            WorkoutSet.objects.filter(
                pk=self.workout_set.pk
            ).exists()
        )

    def test_cannot_delete_other_users_set(self):
        url = reverse(
            "set_delete",
            args=[self.other_session.pk, self.other_set.pk],
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 404)

        self.assertTrue(
            WorkoutSet.objects.filter(
                pk=self.other_set.pk
            ).exists()
        )

    def test_completed_session_blocks_changes(self):
        self.session.completed_at = timezone.now()
        self.session.save()

        edit_response = self.client.post(
            self.edit_url,
            {
                "weight_kg": "100.00",
                "reps": "5",
            },
        )

        delete_response = self.client.post(
            self.delete_url
        )

        self.assertEqual(edit_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)

        self.workout_set.refresh_from_db()

        self.assertEqual(
            self.workout_set.weight_kg,
            Decimal("60.00"),
        )

    def test_login_required_for_set_changes(self):
        self.client.logout()

        edit_response = self.client.get(self.edit_url)
        delete_response = self.client.post(self.delete_url)

        self.assertEqual(edit_response.status_code, 302)
        self.assertEqual(delete_response.status_code, 302)

        self.assertTrue(
            WorkoutSet.objects.filter(
                pk=self.workout_set.pk
            ).exists()
        )
