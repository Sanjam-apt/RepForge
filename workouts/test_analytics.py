
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from .models import Exercise, WorkoutSession, WorkoutSet
from .services import (
    estimate_one_rep_max,
    calculate_session_metrics,
)


class OneRepMaxTests(SimpleTestCase):

    def test_single_rep_returns_actual_weight(self):
        result = estimate_one_rep_max(
            Decimal("90.00"), 1
        )
        self.assertEqual(result, Decimal("90.00"))

    def test_epley_formula(self):
        result = estimate_one_rep_max(
            Decimal("70.00"), 6
        )
        self.assertEqual(result, Decimal("84.00"))

    def test_rounding(self):
        result = estimate_one_rep_max(
            Decimal("100.00"), 5
        )
        self.assertEqual(result, Decimal("116.67"))

    def test_high_reps_not_estimated(self):
        result = estimate_one_rep_max(
            Decimal("60.00"), 12
        )
        self.assertIsNone(result)

    def test_zero_weight_not_estimated(self):
        result = estimate_one_rep_max(
            Decimal("0.00"), 8
        )
        self.assertIsNone(result)


class SessionMetricsTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="analyticsuser",
            password="StrongPass2026!",
        )

        self.session = WorkoutSession.objects.create(
            user=self.user,
            title="Push Day",
        )

        self.bench = Exercise.objects.create(
            user=self.user,
            name="Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

        self.squat = Exercise.objects.create(
            user=self.user,
            name="Squat",
            muscle_group="legs",
            equipment="barbell",
        )

    def log_set(
        self,
        exercise,
        number,
        weight,
        reps,
        warmup=False,
    ):
        return WorkoutSet.objects.create(
            session=self.session,
            exercise=exercise,
            set_number=number,
            weight_kg=Decimal(weight),
            reps=reps,
            is_warmup=warmup,
        )

    def get_metrics(self):
        sets = list(
            self.session.sets.select_related("exercise")
            .order_by("exercise__name", "set_number")
        )

        return calculate_session_metrics(sets)

    def test_training_volume_excludes_warmups(self):
        self.log_set(
            self.bench, 1, "20.00", 10, warmup=True
        )
        self.log_set(self.bench, 2, "60.00", 10)
        self.log_set(self.bench, 3, "65.00", 8)
        self.log_set(self.bench, 4, "70.00", 6)

        metrics = self.get_metrics()

        self.assertEqual(
            metrics["training_volume"],
            Decimal("1540.00"),
        )
        self.assertEqual(
            metrics["working_set_count"], 3
        )

    def test_best_estimates_per_exercise(self):
        self.log_set(self.bench, 1, "60.00", 10)
        self.log_set(self.bench, 2, "70.00", 6)
        self.log_set(self.squat, 1, "100.00", 5)

        metrics = self.get_metrics()

        results = {
            item["exercise_name"]: item["estimated_1rm"]
            for item in metrics["best_estimates"]
        }

        self.assertEqual(
            results["Bench Press"],
            Decimal("84.00"),
        )
        self.assertEqual(
            results["Squat"],
            Decimal("116.67"),
        )

    def test_warmup_does_not_affect_estimate(self):
        self.log_set(
            self.bench, 1, "100.00", 5, warmup=True
        )
        self.log_set(self.bench, 2, "60.00", 5)

        metrics = self.get_metrics()

        self.assertEqual(
            metrics["best_estimates"][0]["estimated_1rm"],
            Decimal("70.00"),
        )

    def test_bodyweight_without_external_load(self):
        pushup = Exercise.objects.create(
            user=self.user,
            name="Push-up",
            muscle_group="chest",
            equipment="bodyweight",
        )

        self.log_set(pushup, 1, "0.00", 15)

        metrics = self.get_metrics()

        self.assertEqual(
            metrics["training_volume"],
            Decimal("0.00"),
        )
        self.assertEqual(
            metrics["working_set_count"], 1
        )
        self.assertEqual(
            metrics["best_estimates"], []
        )
