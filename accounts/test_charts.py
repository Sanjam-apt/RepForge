
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from workouts.chart_services import (
    get_strength_chart,
    get_weekly_volume_chart,
)
from workouts.models import (
    Exercise,
    WorkoutSession,
    WorkoutSet,
)


class DashboardChartTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="chartuser",
            password="StrongPass2026!",
        )

        self.other_user = User.objects.create_user(
            username="otherchartuser",
        )

        self.bench = Exercise.objects.create(
            user=self.user,
            name="Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

        self.other_bench = Exercise.objects.create(
            user=self.other_user,
            name="Private Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

        self.today = timezone.localdate()

        self.client.force_login(self.user)

    def make_session(
        self,
        days_ago=0,
        user=None,
        completed=True,
    ):
        date = self.today - timedelta(days=days_ago)

        finish_time = timezone.make_aware(
            datetime.combine(date, time(12, 0))
        )

        return WorkoutSession.objects.create(
            user=user or self.user,
            title="Training Session",
            started_at=finish_time - timedelta(minutes=45),
            completed_at=finish_time if completed else None,
        )

    def add_set(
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
            set_number=number,
            weight_kg=Decimal(weight),
            reps=reps,
            is_warmup=warmup,
        )

    def test_empty_volume_chart_has_eight_weeks(self):
        result = get_weekly_volume_chart(
            self.user,
            today=self.today,
        )

        self.assertEqual(len(result["labels"]), 8)
        self.assertEqual(result["values"], [0.0] * 8)

    def test_weekly_volume_excludes_warmups(self):
        session = self.make_session()

        self.add_set(
            session, "20.00", 10,
            number=1, warmup=True,
        )
        self.add_set(session, "60.00", 10, number=2)
        self.add_set(session, "65.00", 8, number=3)

        result = get_weekly_volume_chart(
            self.user,
            today=self.today,
        )

        self.assertEqual(result["values"][-1], 1120.0)

    def test_volume_is_grouped_by_week(self):
        previous = self.make_session(days_ago=7)
        current = self.make_session()

        self.add_set(previous, "50.00", 10)
        self.add_set(current, "60.00", 10)

        result = get_weekly_volume_chart(
            self.user,
            today=self.today,
        )

        self.assertEqual(result["values"][-2], 500.0)
        self.assertEqual(result["values"][-1], 600.0)

    def test_active_sessions_do_not_count(self):
        active = self.make_session(completed=False)
        self.add_set(active, "100.00", 10)

        result = get_weekly_volume_chart(
            self.user,
            today=self.today,
        )

        self.assertEqual(sum(result["values"]), 0.0)

    def test_other_users_volume_is_private(self):
        private = self.make_session(
            user=self.other_user
        )

        self.add_set(
            private,
            "200.00",
            10,
            exercise=self.other_bench,
        )

        result = get_weekly_volume_chart(
            self.user,
            today=self.today,
        )

        self.assertEqual(sum(result["values"]), 0.0)

    def test_older_weeks_are_excluded(self):
        old = self.make_session(days_ago=70)
        self.add_set(old, "100.00", 10)

        result = get_weekly_volume_chart(
            self.user,
            today=self.today,
        )

        self.assertEqual(sum(result["values"]), 0.0)

    def test_strength_keeps_best_set_per_session(self):
        session = self.make_session()

        self.add_set(session, "60.00", 8, number=1)
        self.add_set(session, "70.00", 6, number=2)

        result = get_strength_chart(
            self.user,
            self.bench,
        )

        self.assertEqual(result["values"], [84.0])

    def test_strength_excludes_ineligible_sets(self):
        session = self.make_session()

        self.add_set(
            session,
            "100.00",
            5,
            number=1,
            warmup=True,
        )
        self.add_set(session, "60.00", 12, number=2)
        self.add_set(session, "60.00", 6, number=3)

        result = get_strength_chart(
            self.user,
            self.bench,
        )

        self.assertEqual(result["values"], [72.0])

    def test_strength_excludes_active_and_private_sessions(self):
        completed = self.make_session(days_ago=1)
        active = self.make_session(completed=False)

        private = self.make_session(
            user=self.other_user
        )

        self.add_set(completed, "60.00", 6)
        self.add_set(active, "100.00", 5)

        self.add_set(
            private,
            "200.00",
            5,
            exercise=self.other_bench,
        )

        result = get_strength_chart(
            self.user,
            self.bench,
        )

        self.assertEqual(result["values"], [72.0])

    def test_strength_shows_last_twelve_sessions(self):
        for days_ago in range(12, -1, -1):
            session = self.make_session(
                days_ago=days_ago
            )

            weight = 72 - days_ago

            self.add_set(
                session,
                str(weight),
                1,
            )

        result = get_strength_chart(
            self.user,
            self.bench,
        )

        self.assertEqual(len(result["labels"]), 12)

        self.assertEqual(
            result["values"],
            [float(n) for n in range(61, 73)],
        )

    def test_dashboard_contains_chart_data(self):
        response = self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "weekly-volume-data",
        )

        self.assertContains(
            response,
            "strength-data",
        )

        self.assertContains(
            response,
            "dashboard_charts.js",
        )

    def test_foreign_and_invalid_exercise_ids_return_404(self):
        url = reverse("dashboard")

        foreign = self.client.get(
            url,
            {"exercise": self.other_bench.pk},
        )

        invalid = self.client.get(
            url,
            {"exercise": "invalid"},
        )

        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(invalid.status_code, 404)

    def test_empty_exercise_library_is_supported(self):
        self.bench.delete()

        response = self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "Add an exercise",
        )

        self.assertEqual(
            response.context["strength_chart"]["values"],
            [],
        )
