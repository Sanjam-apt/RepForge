
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Exercise, WorkoutSession, WorkoutSet
from .progression import get_exercise_comparisons


class ProgressionTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="progressuser",
            password="StrongPass2026!",
        )

        self.now = timezone.now()

        self.bench = Exercise.objects.create(
            user=self.user,
            name="Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

        self.previous = WorkoutSession.objects.create(
            user=self.user,
            title="Previous Push Day",
            started_at=(
                self.now - timedelta(days=7, hours=1)
            ),
            completed_at=(
                self.now - timedelta(days=7)
            ),
        )

        self.current = WorkoutSession.objects.create(
            user=self.user,
            title="Current Push Day",
            started_at=self.now,
        )

        self.client.force_login(self.user)

    def log(
        self,
        session,
        number,
        weight,
        reps,
        exercise=None,
        warmup=False,
    ):
        return WorkoutSet.objects.create(
            session=session,
            exercise=exercise or self.bench,
            set_number=number,
            weight_kg=Decimal(weight),
            reps=reps,
            is_warmup=warmup,
        )

    def comparisons(self):
        sets = list(
            self.current.sets.select_related("exercise")
        )

        return get_exercise_comparisons(
            self.current,
            sets,
        )

    def rows_by_label(self):
        rows = self.comparisons()[0]["rows"]

        return {
            row["label"]: row
            for row in rows
        }

    def test_calculates_progression_correctly(self):
        self.log(self.previous, 1, "60.00", 8)
        self.log(self.current, 1, "62.50", 8)

        rows = self.rows_by_label()

        self.assertEqual(
            rows["Top weight"]["change"],
            "+2.50 kg",
        )

        self.assertEqual(
            rows["Working volume"]["change"],
            "+20.00 kg",
        )

        self.assertEqual(
            rows["Estimated 1RM"]["change"],
            "+3.17 kg",
        )

        self.assertEqual(
            rows["Total reps"]["change"],
            "No change",
        )

    def test_finds_previous_matching_exercise(self):
        older = WorkoutSession.objects.create(
            user=self.user,
            title="Older Push Day",
            started_at=(
                self.now - timedelta(days=14, hours=1)
            ),
            completed_at=(
                self.now - timedelta(days=14)
            ),
        )

        self.log(older, 1, "50.00", 8)
        self.log(self.previous, 1, "60.00", 8)

        squat = Exercise.objects.create(
            user=self.user,
            name="Squat",
            muscle_group="legs",
            equipment="barbell",
        )

        unrelated = WorkoutSession.objects.create(
            user=self.user,
            title="Recent Leg Day",
            started_at=(
                self.now - timedelta(days=1, hours=1)
            ),
            completed_at=(
                self.now - timedelta(days=1)
            ),
        )

        self.log(
            unrelated, 1, "100.00", 5,
            exercise=squat,
        )

        self.log(self.current, 1, "62.50", 8)

        result = self.comparisons()[0]

        self.assertEqual(
            result["previous_session"],
            self.previous,
        )

    def test_ignores_unfinished_previous_workout(self):
        self.log(self.previous, 1, "60.00", 8)

        unfinished = WorkoutSession.objects.create(
            user=self.user,
            title="Unfinished Push Day",
            started_at=(
                self.now - timedelta(days=1)
            ),
        )

        self.log(unfinished, 1, "90.00", 5)
        self.log(self.current, 1, "62.50", 8)

        self.assertEqual(
            self.comparisons()[0]["previous_session"],
            self.previous,
        )

    def test_does_not_compare_future_workouts(self):
        self.log(self.previous, 1, "60.00", 8)

        future = WorkoutSession.objects.create(
            user=self.user,
            title="Future Push Day",
            started_at=self.now + timedelta(days=1),
            completed_at=(
                self.now + timedelta(days=1, hours=1)
            ),
        )

        self.log(future, 1, "100.00", 5)
        self.log(self.current, 1, "62.50", 8)

        self.assertEqual(
            self.comparisons()[0]["previous_session"],
            self.previous,
        )

    def test_first_workout_has_no_baseline(self):
        self.log(self.current, 1, "60.00", 8)

        result = self.comparisons()[0]

        self.assertIsNone(
            result["previous_session"]
        )
        self.assertEqual(result["rows"], [])

    def test_warmups_are_excluded(self):
        self.log(
            self.previous, 1, "100.00", 5,
            warmup=True,
        )
        self.log(self.previous, 2, "60.00", 8)

        self.log(
            self.current, 1, "120.00", 5,
            warmup=True,
        )
        self.log(self.current, 2, "62.50", 8)

        rows = self.rows_by_label()

        self.assertEqual(
            rows["Top weight"]["previous"],
            "60.00 kg",
        )
        self.assertEqual(
            rows["Top weight"]["current"],
            "62.50 kg",
        )

    def test_warmup_only_current_is_excluded(self):
        self.log(self.previous, 1, "60.00", 8)

        self.log(
            self.current, 1, "20.00", 10,
            warmup=True,
        )

        self.assertEqual(self.comparisons(), [])

    def test_zero_weight_bodyweight_comparison(self):
        pushup = Exercise.objects.create(
            user=self.user,
            name="Push-up",
            muscle_group="chest",
            equipment="bodyweight",
        )

        self.log(
            self.previous, 1, "0.00", 10,
            exercise=pushup,
        )
        self.log(
            self.current, 1, "0.00", 15,
            exercise=pushup,
        )

        rows = self.rows_by_label()

        self.assertEqual(
            rows["Total reps"]["change"],
            "+5 reps",
        )

        self.assertEqual(
            rows["Estimated 1RM"]["change"],
            "N/A",
        )

        self.assertEqual(
            rows["Top weight"]["change"],
            "N/A",
        )

    def test_warmup_only_previous_is_ignored(self):
        self.log(
            self.previous, 1, "40.00", 10,
            warmup=True,
        )
        self.log(self.current, 1, "60.00", 8)

        self.assertIsNone(
            self.comparisons()[0]["previous_session"]
        )

    def test_another_users_history_is_ignored(self):
        User = get_user_model()

        other_user = User.objects.create_user(
            username="otherprogressuser"
        )

        other_bench = Exercise.objects.create(
            user=other_user,
            name="Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

        other_session = WorkoutSession.objects.create(
            user=other_user,
            title="Private Push Day",
            started_at=(
                self.now - timedelta(days=1, hours=1)
            ),
            completed_at=(
                self.now - timedelta(days=1)
            ),
        )

        self.log(
            other_session, 1, "100.00", 5,
            exercise=other_bench,
        )

        self.log(self.current, 1, "60.00", 8)

        self.assertIsNone(
            self.comparisons()[0]["previous_session"]
        )

    def test_workout_page_displays_progression(self):
        self.log(self.previous, 1, "60.00", 8)
        self.log(self.current, 1, "62.50", 8)

        response = self.client.get(
            reverse(
                "session_detail",
                args=[self.current.pk],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "Progressive Overload",
        )

        self.assertContains(
            response,
            "Previous Push Day",
        )

        self.assertContains(
            response,
            "+2.50 kg",
        )
