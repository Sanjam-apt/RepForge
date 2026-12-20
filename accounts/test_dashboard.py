
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from workouts.models import (
    Exercise,
    WorkoutSession,
    WorkoutSet,
)


class DashboardAnalyticsTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="dashboarduser",
            password="StrongPass2026!",
        )

        self.other_user = User.objects.create_user(
            username="otherdashboarduser",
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

        self.today = timezone.localdate()

        self.monday = self.today - timedelta(
            days=self.today.weekday()
        )

        self.url = reverse("dashboard")

        self.client.force_login(self.user)

    def create_session(
        self,
        title,
        day=None,
        user=None,
        duration_minutes=45,
        completed=True,
    ):
        finish_time = timezone.make_aware(
            datetime.combine(
                day or self.today,
                time(14, 0),
            )
        )

        return WorkoutSession.objects.create(
            user=user or self.user,
            title=title,
            started_at=(
                finish_time
                - timedelta(minutes=duration_minutes)
            ),
            completed_at=(
                finish_time if completed else None
            ),
        )

    def log_set(
        self,
        session,
        number,
        weight,
        reps,
        warmup=False,
        exercise=None,
    ):
        return WorkoutSet.objects.create(
            session=session,
            exercise=exercise or self.exercise,
            set_number=number,
            weight_kg=Decimal(weight),
            reps=reps,
            is_warmup=warmup,
        )

    def test_dashboard_requires_login(self):
        self.client.logout()

        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={self.url}",
        )

    def test_dashboard_loads(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "Welcome, dashboarduser!",
        )

        self.assertContains(
            response,
            "Training Volume",
        )

    def test_empty_dashboard(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.context["weekly_workout_count"],
            0,
        )
        self.assertEqual(
            response.context["weekly_working_sets"],
            0,
        )
        self.assertEqual(
            response.context["weekly_volume"],
            Decimal("0.00"),
        )
        self.assertEqual(
            response.context["weekly_duration"],
            "0m",
        )

    def test_weekly_volume_excludes_warmups(self):
        session = self.create_session("Push Day")

        self.log_set(session, 1, "20.00", 10, True)
        self.log_set(session, 2, "60.00", 10)
        self.log_set(session, 3, "65.00", 8)

        response = self.client.get(self.url)

        self.assertEqual(
            response.context["weekly_workout_count"],
            1,
        )
        self.assertEqual(
            response.context["weekly_working_sets"],
            2,
        )
        self.assertEqual(
            response.context["weekly_volume"],
            Decimal("1120.00"),
        )

    def test_previous_week_excluded_from_stats(self):
        previous_sunday = (
            self.monday - timedelta(days=1)
        )

        self.create_session(
            "Previous Week Workout",
            day=previous_sunday,
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.context["weekly_workout_count"],
            0,
        )

        self.assertContains(
            response,
            "Previous Week Workout",
        )

    def test_active_workouts_excluded_from_stats(self):
        self.create_session(
            "Active Push Day",
            completed=False,
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.context["weekly_workout_count"],
            0,
        )

        self.assertContains(
            response,
            "Active Push Day",
        )

    def test_other_users_data_is_private(self):
        other_session = self.create_session(
            "Private Workout",
            user=self.other_user,
        )

        self.log_set(
            other_session,
            1,
            "100.00",
            10,
            exercise=self.other_exercise,
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.context["weekly_volume"],
            Decimal("0.00"),
        )

        self.assertNotContains(
            response,
            "Private Workout",
        )

    def test_recent_workouts_limited_to_five(self):
        for i in range(6):
            self.create_session(
                f"Workout {i}",
                day=(
                    self.today - timedelta(days=i + 1)
                ),
            )

        response = self.client.get(self.url)

        recent = list(
            response.context["recent_sessions"]
        )

        self.assertEqual(len(recent), 5)
        self.assertEqual(
            recent[0].title,
            "Workout 0",
        )

    def test_weekly_training_duration(self):
        self.create_session(
            "Push Day",
            duration_minutes=45,
        )

        self.create_session(
            "Pull Day",
            duration_minutes=30,
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.context["weekly_duration"],
            "1h 15m",
        )

        self.assertEqual(
            response.context["weekly_workout_count"],
            2,
        )

    def test_completion_time_determines_week(self):
        monday_midnight = timezone.make_aware(
            datetime.combine(
                self.monday,
                time(0, 0),
            )
        )

        completed_at = (
            monday_midnight + timedelta(minutes=15)
        )

        WorkoutSession.objects.create(
            user=self.user,
            title="Midnight Workout",
            started_at=(
                completed_at - timedelta(minutes=30)
            ),
            completed_at=completed_at,
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.context["weekly_workout_count"],
            1,
        )
