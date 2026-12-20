
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import Exercise, WorkoutSession, WorkoutSet
from .set_services import (
    SessionNotEditable,
    create_logged_set,
    update_logged_set,
    delete_logged_set,
)


class WorkoutSetServiceTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="setserviceuser",
            password="StrongPass2026!",
        )

        self.other_user = User.objects.create_user(
            username="othersetserviceuser",
            password="StrongPass2026!",
        )

        self.session = WorkoutSession.objects.create(
            user=self.user,
            title="Push Day",
        )

        self.exercise = Exercise.objects.create(
            user=self.user,
            name="Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

        self.client.force_login(self.user)

    def unsaved_set(
        self,
        weight="60.00",
        reps=8,
        exercise=None,
    ):
        return WorkoutSet(
            exercise=exercise or self.exercise,
            weight_kg=Decimal(weight),
            reps=reps,
            is_warmup=False,
        )

    def add_set(self, weight="60.00", reps=8):
        return create_logged_set(
            user=self.user,
            session=self.session,
            workout_set=self.unsaved_set(weight, reps),
        )

    def finish_session_in_database(self):
        WorkoutSession.objects.filter(
            pk=self.session.pk
        ).update(
            completed_at=(
                self.session.started_at
                + timedelta(minutes=30)
            )
        )

    def test_assigns_sequential_set_numbers(self):
        first = self.add_set()
        second = self.add_set()

        self.assertEqual(first.set_number, 1)
        self.assertEqual(second.set_number, 2)

    def test_numbering_is_separate_for_each_exercise(self):
        self.add_set()

        squat = Exercise.objects.create(
            user=self.user,
            name="Squat",
            muscle_group="legs",
            equipment="barbell",
        )

        squat_set = create_logged_set(
            user=self.user,
            session=self.session,
            workout_set=self.unsaved_set(
                exercise=squat
            ),
        )

        self.assertEqual(squat_set.set_number, 1)

    def test_uses_available_number_after_last_deletion(self):
        self.add_set()
        second = self.add_set()

        delete_logged_set(
            user=self.user,
            workout_set=second,
        )

        replacement = self.add_set()

        self.assertEqual(replacement.set_number, 2)

    def test_completed_session_rejects_new_set(self):
        self.finish_session_in_database()

        with self.assertRaises(SessionNotEditable):
            self.add_set()

        self.assertEqual(
            WorkoutSet.objects.count(),
            0,
        )

    def test_completed_session_rejects_edit(self):
        workout_set = self.add_set()
        self.finish_session_in_database()

        with self.assertRaises(SessionNotEditable):
            update_logged_set(
                user=self.user,
                workout_set=workout_set,
                values={
                    "weight_kg": Decimal("90.00"),
                    "reps": 5,
                    "is_warmup": False,
                },
            )

        workout_set.refresh_from_db()

        self.assertEqual(
            workout_set.weight_kg,
            Decimal("60.00"),
        )

    def test_completed_session_rejects_delete(self):
        workout_set = self.add_set()
        self.finish_session_in_database()

        with self.assertRaises(SessionNotEditable):
            delete_logged_set(
                user=self.user,
                workout_set=workout_set,
            )

        self.assertTrue(
            WorkoutSet.objects.filter(
                pk=workout_set.pk
            ).exists()
        )

    def test_other_user_cannot_write_to_session(self):
        with self.assertRaises(SessionNotEditable):
            create_logged_set(
                user=self.other_user,
                session=self.session,
                workout_set=self.unsaved_set(),
            )

        self.assertEqual(
            WorkoutSet.objects.count(),
            0,
        )

    def test_other_users_exercise_cannot_be_logged(self):
        private_exercise = Exercise.objects.create(
            user=self.other_user,
            name="Private Exercise",
            muscle_group="back",
            equipment="cable",
        )

        with self.assertRaises(ValidationError):
            create_logged_set(
                user=self.user,
                session=self.session,
                workout_set=self.unsaved_set(
                    exercise=private_exercise
                ),
            )

        self.assertEqual(
            WorkoutSet.objects.count(),
            0,
        )

    def test_edit_and_delete_preserve_other_sets(self):
        first = self.add_set()
        second = self.add_set()
        third = self.add_set()

        updated = update_logged_set(
            user=self.user,
            workout_set=first,
            values={
                "weight_kg": Decimal("65.00"),
                "reps": 10,
                "is_warmup": True,
            },
        )

        self.assertEqual(
            updated.weight_kg,
            Decimal("65.00"),
        )
        self.assertEqual(updated.reps, 10)
        self.assertTrue(updated.is_warmup)
        self.assertEqual(updated.set_number, 1)

        delete_logged_set(
            user=self.user,
            workout_set=second,
        )

        remaining_numbers = list(
            WorkoutSet.objects.filter(
                session=self.session
            )
            .order_by("set_number")
            .values_list("set_number", flat=True)
        )

        self.assertEqual(
            remaining_numbers,
            [1, 3],
        )

        fourth = self.add_set()

        self.assertEqual(fourth.set_number, 4)

        third.refresh_from_db()
        self.assertEqual(third.set_number, 3)

    def test_complete_http_create_edit_delete_flow(self):
        detail_url = reverse(
            "session_detail",
            args=[self.session.pk],
        )

        create_response = self.client.post(
            reverse(
                "set_create",
                args=[self.session.pk],
            ),
            {
                "exercise": self.exercise.pk,
                "weight_kg": "60.00",
                "reps": "8",
            },
        )

        self.assertRedirects(
            create_response,
            detail_url,
        )

        workout_set = WorkoutSet.objects.get(
            session=self.session,
            exercise=self.exercise,
        )

        edit_response = self.client.post(
            reverse(
                "set_edit",
                args=[self.session.pk, workout_set.pk],
            ),
            {
                "weight_kg": "65.00",
                "reps": "10",
            },
        )

        self.assertRedirects(
            edit_response,
            detail_url,
        )

        workout_set.refresh_from_db()

        self.assertEqual(
            workout_set.weight_kg,
            Decimal("65.00"),
        )

        delete_response = self.client.post(
            reverse(
                "set_delete",
                args=[self.session.pk, workout_set.pk],
            ),
        )

        self.assertRedirects(
            delete_response,
            detail_url,
        )

        self.assertFalse(
            WorkoutSet.objects.filter(
                pk=workout_set.pk
            ).exists()
        )
