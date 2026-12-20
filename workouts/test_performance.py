
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from .dashboard import get_dashboard_context
from .models import Exercise, WorkoutSession, WorkoutSet
from .progress import get_exercise_progress
from .progression import get_exercise_comparisons
from .records import get_user_personal_records


class QueryPerformanceTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="performanceuser",
            password="StrongPass2026!",
        )

        self.now = timezone.now()

        self.previous = WorkoutSession.objects.create(
            user=self.user,
            title="Previous Workout",
            started_at=(
                self.now - timedelta(days=7, hours=1)
            ),
            completed_at=(
                self.now - timedelta(days=7)
            ),
        )

        self.current = WorkoutSession.objects.create(
            user=self.user,
            title="Current Workout",
            started_at=self.now,
        )

        self.bench = Exercise.objects.create(
            user=self.user,
            name="Bench Press",
            muscle_group="chest",
            equipment="barbell",
        )

    def create_exercise(self, name):
        return Exercise.objects.create(
            user=self.user,
            name=name,
            muscle_group="back",
            equipment="cable",
        )

    def log(
        self,
        session,
        exercise,
        weight="60.00",
        reps=8,
        warmup=False,
    ):
        last_number = WorkoutSet.objects.filter(
            session=session,
            exercise=exercise,
        ).count()

        return WorkoutSet.objects.create(
            session=session,
            exercise=exercise,
            set_number=last_number + 1,
            weight_kg=Decimal(weight),
            reps=reps,
            is_warmup=warmup,
        )

    def current_sets(self):
        return list(
            self.current.sets.select_related(
                "exercise"
            )
        )

    def test_six_exercises_use_three_queries(self):
        exercises = [self.bench]

        for number in range(5):
            exercises.append(
                self.create_exercise(
                    f"Cable Exercise {number}"
                )
            )

        for exercise in exercises:
            self.log(
                self.previous, exercise, "50.00", 8
            )
            self.log(
                self.current, exercise, "55.00", 8
            )

        current_sets = self.current_sets()

        with self.assertNumQueries(3):
            comparisons = get_exercise_comparisons(
                self.current,
                current_sets,
            )

        self.assertEqual(len(comparisons), 6)

        for comparison in comparisons:
            self.assertEqual(
                comparison["previous_session"],
                self.previous,
            )

            rows = {
                row["label"]: row
                for row in comparison["rows"]
            }

            self.assertEqual(
                rows["Top weight"]["change"],
                "+5.00 kg",
            )

    def test_each_exercise_finds_its_own_baseline(self):
        squat = self.create_exercise("Squat")

        newer = WorkoutSession.objects.create(
            user=self.user,
            title="Recent Leg Workout",
            started_at=(
                self.now - timedelta(days=2, hours=1)
            ),
            completed_at=(
                self.now - timedelta(days=2)
            ),
        )

        self.log(self.previous, self.bench)
        self.log(newer, squat, "100.00", 5)

        self.log(self.current, self.bench)
        self.log(self.current, squat, "105.00", 5)

        current_sets = self.current_sets()

        with self.assertNumQueries(3):
            comparisons = get_exercise_comparisons(
                self.current,
                current_sets,
            )

        by_name = {
            item["exercise_name"]: item
            for item in comparisons
        }

        self.assertEqual(
            by_name["Bench Press"]["previous_session"],
            self.previous,
        )

        self.assertEqual(
            by_name["Squat"]["previous_session"],
            newer,
        )

    def test_overlapping_workout_is_not_previous(self):
        overlapping = WorkoutSession.objects.create(
            user=self.user,
            title="Overlapping Workout",
            started_at=(
                self.now - timedelta(hours=1)
            ),
            completed_at=(
                self.now + timedelta(minutes=10)
            ),
        )

        self.log(self.previous, self.bench)
        self.log(overlapping, self.bench, "90.00", 5)
        self.log(self.current, self.bench)

        result = get_exercise_comparisons(
            self.current,
            self.current_sets(),
        )

        self.assertEqual(
            result[0]["previous_session"],
            self.previous,
        )

    def test_warmup_only_history_is_not_baseline(self):
        self.log(
            self.previous,
            self.bench,
            warmup=True,
        )
        self.log(self.current, self.bench)

        current_sets = self.current_sets()

        with self.assertNumQueries(1):
            result = get_exercise_comparisons(
                self.current,
                current_sets,
            )

        self.assertIsNone(
            result[0]["previous_session"]
        )

    def test_no_working_sets_skips_database(self):
        self.log(
            self.current,
            self.bench,
            warmup=True,
        )

        current_sets = self.current_sets()

        with self.assertNumQueries(0):
            result = get_exercise_comparisons(
                self.current,
                current_sets,
            )

        self.assertEqual(result, [])

    def test_personal_records_use_one_query(self):
        self.log(
            self.previous,
            self.bench,
            "70.00",
            6,
        )

        with self.assertNumQueries(1):
            records = get_user_personal_records(
                self.user
            )

        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0]["exercise_name"],
            "Bench Press",
        )

    def test_exercise_progress_uses_one_query(self):
        self.log(
            self.previous,
            self.bench,
            "70.00",
            6,
        )

        with self.assertNumQueries(1):
            result = get_exercise_progress(
                self.user,
                self.bench,
            )

        self.assertEqual(
            result["completed_sessions"],
            1,
        )

        self.assertEqual(
            result["all_time_volume"],
            Decimal("420.00"),
        )

    def test_dashboard_uses_four_queries(self):
        completed = WorkoutSession.objects.create(
            user=self.user,
            title="Today's Completed Workout",
            started_at=(
                self.now - timedelta(hours=1)
            ),
            completed_at=self.now,
        )

        self.log(
            completed,
            self.bench,
            "60.00",
            8,
        )

        with self.assertNumQueries(4):
            context = get_dashboard_context(
                self.user
            )

            # Evaluate lazy QuerySets inside the count.
            active = list(
                context["active_sessions"]
            )
            recent = list(
                context["recent_sessions"]
            )

        self.assertEqual(
            context["weekly_workout_count"],
            1,
        )

        self.assertEqual(
            context["weekly_volume"],
            Decimal("480.00"),
        )

        self.assertTrue(active)
        self.assertTrue(recent)
