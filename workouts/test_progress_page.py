
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Exercise, WorkoutSession, WorkoutSet
from .progress import get_exercise_progress


class ProgressPageTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="progresslifter",
            password="StrongPass2026!",
        )

        self.other_user = User.objects.create_user(
            username="privateuser",
        )

        self.bench = Exercise.objects.create(
            user=self.user,
            name="Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

        self.private_exercise = Exercise.objects.create(
            user=self.other_user,
            name="Secret Squat",
            muscle_group="legs",
            equipment="barbell",
        )

        self.now = timezone.now()
        self.url = reverse("progress")

        self.client.force_login(self.user)

    def create_session(
        self,
        title,
        days_ago=1,
        user=None,
        completed=True,
    ):
        finish_time = self.now - timedelta(
            days=days_ago
        )

        return WorkoutSession.objects.create(
            user=user or self.user,
            title=title,
            started_at=(
                finish_time - timedelta(minutes=45)
            ),
            completed_at=(
                finish_time if completed else None
            ),
        )

    def log_set(
        self,
        session,
        weight,
        reps,
        number=1,
        exercise=None,
        warmup=False,
    ):
        return WorkoutSet.objects.create(
            session=session,
            exercise=exercise or self.bench,
            weight_kg=Decimal(weight),
            reps=reps,
            set_number=number,
            is_warmup=warmup,
        )

    def get_progress(self, exercise=None):
        return get_exercise_progress(
            self.user,
            exercise or self.bench,
        )

    def test_login_required(self):
        self.client.logout()

        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={self.url}",
        )

    def test_empty_exercise_library(self):
        self.bench.delete()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Your exercise library is empty",
        )

    def test_no_completed_exercise_history(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "No completed exercise history",
        )

        self.assertEqual(
            response.context["progress"]["completed_sessions"],
            0,
        )

    def test_default_and_selected_exercise(self):
        squat = Exercise.objects.create(
            user=self.user,
            name="Squat",
            muscle_group="legs",
            equipment="barbell",
        )

        default_response = self.client.get(self.url)

        self.assertEqual(
            default_response.context[
                "selected_exercise"
            ],
            self.bench,
        )

        selected_response = self.client.get(
            self.url,
            {"exercise": squat.pk},
        )

        self.assertEqual(
            selected_response.context[
                "selected_exercise"
            ],
            squat,
        )

    def test_summary_and_strength_change(self):
        previous = self.create_session(
            "Previous Push Day",
            days_ago=7,
        )

        current = self.create_session(
            "Current Push Day",
            days_ago=1,
        )

        self.log_set(previous, "60.00", 8)
        self.log_set(current, "65.00", 8)

        result = self.get_progress()

        self.assertEqual(
            result["completed_sessions"],
            2,
        )

        self.assertEqual(
            result["all_time_volume"],
            Decimal("1000.00"),
        )

        self.assertEqual(
            result["best_e1rm"],
            Decimal("82.33"),
        )

        self.assertEqual(
            result["change_label"],
            "+6.33 kg",
        )

        self.assertEqual(
            result["volume_chart"]["values"],
            [480.0, 520.0],
        )

        self.assertEqual(
            result["strength_chart"]["values"],
            [76.0, 82.33],
        )

    def test_warmups_are_excluded(self):
        session = self.create_session("Push Day")

        self.log_set(
            session,
            "100.00",
            5,
            number=1,
            warmup=True,
        )

        self.log_set(
            session,
            "60.00",
            8,
            number=2,
        )

        result = self.get_progress()

        self.assertEqual(
            result["all_time_volume"],
            Decimal("480.00"),
        )

        self.assertEqual(
            result["history"][0]["set_count"],
            1,
        )

    def test_unfinished_sessions_are_excluded(self):
        completed = self.create_session(
            "Completed Push Day",
        )

        active = self.create_session(
            "Active Push Day",
            completed=False,
        )

        self.log_set(completed, "60.00", 8)
        self.log_set(active, "100.00", 5)

        result = self.get_progress()

        self.assertEqual(
            result["completed_sessions"],
            1,
        )

        self.assertEqual(
            result["all_time_volume"],
            Decimal("480.00"),
        )

    def test_other_users_data_is_private(self):
        private_session = self.create_session(
            "Private Workout",
            user=self.other_user,
        )

        self.log_set(
            private_session,
            "200.00",
            5,
            exercise=self.private_exercise,
        )

        result = self.get_progress()

        self.assertEqual(
            result["completed_sessions"],
            0,
        )

        response = self.client.get(self.url)

        self.assertNotContains(
            response,
            "Secret Squat",
        )

        self.assertNotContains(
            response,
            "Private Workout",
        )

    def test_foreign_exercise_returns_404(self):
        response = self.client.get(
            self.url,
            {"exercise": self.private_exercise.pk},
        )

        self.assertEqual(
            response.status_code,
            404,
        )

    def test_invalid_exercise_returns_404(self):
        response = self.client.get(
            self.url,
            {"exercise": "not-a-number"},
        )

        self.assertEqual(
            response.status_code,
            404,
        )

    def test_charts_and_history_limit_to_twelve(self):
        for days_ago in range(13, 0, -1):
            session = self.create_session(
                f"Workout {days_ago}",
                days_ago=days_ago,
            )

            self.log_set(
                session,
                "60.00",
                5,
            )

        result = self.get_progress()

        self.assertEqual(
            result["completed_sessions"],
            13,
        )

        self.assertEqual(
            len(result["history"]),
            12,
        )

        self.assertEqual(
            len(result["volume_chart"]["values"]),
            12,
        )

        self.assertEqual(
            result["history"][0]["title"],
            "Workout 1",
        )

        self.assertEqual(
            result["history"][-1]["title"],
            "Workout 12",
        )

    def test_ineligible_and_bodyweight_estimates(self):
        bench_session = self.create_session(
            "High Rep Bench",
            days_ago=7,
        )

        self.log_set(
            bench_session,
            "60.00",
            12,
        )

        bench_result = self.get_progress()

        self.assertEqual(
            bench_result["strength_chart"]["values"],
            [None],
        )

        self.assertEqual(
            bench_result["all_time_volume"],
            Decimal("720.00"),
        )

        pushup = Exercise.objects.create(
            user=self.user,
            name="Push-up",
            muscle_group="chest",
            equipment="bodyweight",
        )

        pushup_session = self.create_session(
            "Push-up Workout",
        )

        self.log_set(
            pushup_session,
            "0.00",
            15,
            exercise=pushup,
        )

        bodyweight_result = self.get_progress(pushup)

        self.assertIsNone(
            bodyweight_result["best_e1rm"],
        )

        self.assertEqual(
            bodyweight_result["all_time_volume"],
            Decimal("0.00"),
        )

        self.assertEqual(
            bodyweight_result["history"][0]["total_reps"],
            15,
        )

    def test_negative_change_and_workout_links(self):
        previous = self.create_session(
            "Strong Push Day",
            days_ago=7,
        )

        current = self.create_session(
            "Recent Push Day",
            days_ago=1,
        )

        self.log_set(previous, "70.00", 6)
        self.log_set(current, "60.00", 6)

        result = self.get_progress()

        self.assertEqual(
            result["best_e1rm"],
            Decimal("84.00"),
        )

        self.assertEqual(
            result["change_label"],
            "-12.00 kg",
        )

        response = self.client.get(self.url)

        self.assertContains(
            response,
            "progress-volume-data",
        )

        self.assertContains(
            response,
            "progress-strength-data",
        )

        self.assertContains(
            response,
            "progress_charts.js",
        )

        self.assertContains(
            response,
            reverse(
                "session_detail",
                args=[current.pk],
            ),
        )
