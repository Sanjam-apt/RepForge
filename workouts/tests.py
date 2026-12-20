
from decimal import Decimal
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import Exercise, WorkoutSession, WorkoutSet


class WorkoutModelTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="testuser"
        )

        self.other_user = User.objects.create_user(
            username="otheruser"
        )

        self.exercise = Exercise.objects.create(
            user=self.user,
            name="Bench Press",
            muscle_group=Exercise.MuscleGroup.CHEST,
            equipment=Exercise.Equipment.BARBELL,
        )

        self.session = WorkoutSession.objects.create(
            user=self.user,
            title="Push Day",
        )

    def test_create_workout_set(self):
        workout_set = WorkoutSet.objects.create(
            session=self.session,
            exercise=self.exercise,
            set_number=1,
            reps=10,
            weight_kg=Decimal("60.00"),
        )

        self.assertEqual(workout_set.reps, 10)
        self.assertEqual(
            workout_set.weight_kg,
            Decimal("60.00"),
        )

    def test_reject_zero_reps(self):
        with self.assertRaises(ValidationError):
            WorkoutSet.objects.create(
                session=self.session,
                exercise=self.exercise,
                set_number=1,
                reps=0,
                weight_kg=Decimal("60.00"),
            )

    def test_reject_negative_weight(self):
        with self.assertRaises(ValidationError):
            WorkoutSet.objects.create(
                session=self.session,
                exercise=self.exercise,
                set_number=1,
                reps=10,
                weight_kg=Decimal("-5.00"),
            )

    def test_reject_duplicate_set_number(self):
        WorkoutSet.objects.create(
            session=self.session,
            exercise=self.exercise,
            set_number=1,
            reps=10,
            weight_kg=Decimal("60.00"),
        )

        with self.assertRaises(ValidationError):
            WorkoutSet.objects.create(
                session=self.session,
                exercise=self.exercise,
                set_number=1,
                reps=8,
                weight_kg=Decimal("65.00"),
            )

    def test_reject_another_users_exercise(self):
        other_exercise = Exercise.objects.create(
            user=self.other_user,
            name="Squat",
            muscle_group=Exercise.MuscleGroup.LEGS,
            equipment=Exercise.Equipment.BARBELL,
        )

        with self.assertRaises(ValidationError):
            WorkoutSet.objects.create(
                session=self.session,
                exercise=other_exercise,
                set_number=1,
                reps=10,
                weight_kg=Decimal("80.00"),
            )

class ExerciseLibraryTests(TestCase):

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
            muscle_group=Exercise.MuscleGroup.CHEST,
            equipment=Exercise.Equipment.BARBELL,
        )

        self.other_exercise = Exercise.objects.create(
            user=self.other_user,
            name="Private Squat",
            muscle_group=Exercise.MuscleGroup.LEGS,
            equipment=Exercise.Equipment.BARBELL,
        )

        self.client.force_login(self.user)

    def test_library_only_shows_own_exercises(self):
        response = self.client.get(
            reverse("exercise_list")
        )

        self.assertContains(response, "Bench Press")
        self.assertNotContains(response, "Private Squat")

    def test_search_filters_exercises(self):
        response = self.client.get(
            reverse("exercise_list"),
            {"q": "Bench"},
        )

        self.assertContains(response, "Bench Press")

    def test_create_exercise_assigns_current_user(self):
        response = self.client.post(
            reverse("exercise_create"),
            {
                "name": "Deadlift",
                "muscle_group": "back",
                "equipment": "barbell",
                "notes": "",
                "user": self.other_user.pk,
            },
        )

        self.assertRedirects(
            response,
            reverse("exercise_list"),
        )

        exercise = Exercise.objects.get(name="Deadlift")
        self.assertEqual(exercise.user, self.user)

    def test_edit_exercise(self):
        response = self.client.post(
            reverse(
                "exercise_edit",
                args=[self.exercise.pk],
            ),
            {
                "name": "Incline Bench Press",
                "muscle_group": "chest",
                "equipment": "barbell",
                "notes": "Upper chest focus",
            },
        )

        self.assertRedirects(
            response,
            reverse("exercise_list"),
        )

        self.exercise.refresh_from_db()

        self.assertEqual(
            self.exercise.name,
            "Incline Bench Press",
        )
        self.assertEqual(self.exercise.user, self.user)

    def test_edit_rejects_duplicate_name(self):
        Exercise.objects.create(
            user=self.user,
            name="Squat",
            muscle_group="legs",
            equipment="barbell",
        )

        response = self.client.post(
            reverse(
                "exercise_edit",
                args=[self.exercise.pk],
            ),
            {
                "name": "squat",
                "muscle_group": "chest",
                "equipment": "barbell",
                "notes": "",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.exercise.refresh_from_db()
        self.assertEqual(self.exercise.name, "Bench Press")

    def test_cannot_view_other_users_edit_page(self):
        response = self.client.get(
            reverse(
                "exercise_edit",
                args=[self.other_exercise.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_cannot_edit_other_users_exercise(self):
        response = self.client.post(
            reverse(
                "exercise_edit",
                args=[self.other_exercise.pk],
            ),
            {
                "name": "Hacked Exercise",
                "muscle_group": "legs",
                "equipment": "barbell",
                "notes": "",
            },
        )

        self.assertEqual(response.status_code, 404)

        self.other_exercise.refresh_from_db()

        self.assertEqual(
            self.other_exercise.name,
            "Private Squat",
        )

    def test_delete_confirmation_does_not_delete(self):
        response = self.client.get(
            reverse(
                "exercise_delete",
                args=[self.exercise.pk],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            Exercise.objects.filter(
                pk=self.exercise.pk
            ).exists()
        )

    def test_delete_exercise_with_post(self):
        response = self.client.post(
            reverse(
                "exercise_delete",
                args=[self.exercise.pk],
            )
        )

        self.assertRedirects(
            response,
            reverse("exercise_list"),
        )

        self.assertFalse(
            Exercise.objects.filter(
                pk=self.exercise.pk
            ).exists()
        )

    def test_cannot_delete_other_users_exercise(self):
        url = reverse(
            "exercise_delete",
            args=[self.other_exercise.pk],
        )

        self.assertEqual(
            self.client.get(url).status_code,
            404,
        )

        self.assertEqual(
            self.client.post(url).status_code,
            404,
        )

        self.assertTrue(
            Exercise.objects.filter(
                pk=self.other_exercise.pk
            ).exists()
        )

    def test_cannot_delete_exercise_with_logged_sets(self):
        session = WorkoutSession.objects.create(
            user=self.user,
            title="Push Day",
        )

        WorkoutSet.objects.create(
            session=session,
            exercise=self.exercise,
            set_number=1,
            reps=10,
            weight_kg=Decimal("60.00"),
        )

        response = self.client.post(
            reverse(
                "exercise_delete",
                args=[self.exercise.pk],
            )
        )

        self.assertEqual(response.status_code, 409)

        self.assertTrue(
            Exercise.objects.filter(
                pk=self.exercise.pk
            ).exists()
        )

    def test_edit_requires_login(self):
        self.client.logout()

        response = self.client.get(
            reverse(
                "exercise_edit",
                args=[self.exercise.pk],
            )
        )

        self.assertEqual(response.status_code, 302)

    def test_delete_requires_login(self):
        self.client.logout()

        response = self.client.post(
            reverse(
                "exercise_delete",
                args=[self.exercise.pk],
            )
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            Exercise.objects.filter(
                pk=self.exercise.pk
            ).exists()
        )
