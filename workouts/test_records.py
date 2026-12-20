
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Exercise, WorkoutSession, WorkoutSet
from .records import get_user_personal_records


class PersonalRecordsTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="recordlifter",
            password="StrongPass2026!",
        )

        self.other_user = User.objects.create_user(
            username="otherrecordlifter",
            password="StrongPass2026!",
        )

        self.now = timezone.now()

        self.completed = WorkoutSession.objects.create(
            user=self.user,
            title="Completed Push Day",
            started_at=self.now - timedelta(hours=2),
            completed_at=self.now - timedelta(hours=1),
        )

        self.active = WorkoutSession.objects.create(
            user=self.user,
            title="Active Push Day",
        )

        self.other_session = WorkoutSession.objects.create(
            user=self.other_user,
            title="Private Workout",
            started_at=self.now - timedelta(hours=2),
            completed_at=self.now - timedelta(hours=1),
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

        self.client.force_login(self.user)

    def log(self, session, exercise, number,
            weight, reps, warmup=False):

        return WorkoutSet.objects.create(
            session=session,
            exercise=exercise,
            set_number=number,
            weight_kg=Decimal(weight),
            reps=reps,
            is_warmup=warmup,
        )

    def get_record(self, name):
        records = get_user_personal_records(self.user)

        return next(
            record for record in records
            if record["exercise_name"] == name
        )

    def metric(self, record, label):
        return next(
            item["entry"]
            for item in record["metrics"]
            if item["label"] == label
        )

    def test_records_page_requires_login(self):
        self.client.logout()

        response = self.client.get(
            reverse("record_list")
        )

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("record_list")}',
        )

    def test_empty_records_page(self):
        response = self.client.get(
            reverse("record_list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "No personal records yet",
        )

    def test_all_four_records_calculated(self):
        self.log(self.completed, self.bench, 1, "60.00", 10)
        self.log(self.completed, self.bench, 2, "70.00", 6)
        self.log(self.completed, self.bench, 3, "65.00", 10)

        record = self.get_record("Bench Press")

        self.assertEqual(
            self.metric(record, "Heaviest weight")["value"],
            Decimal("70.00"),
        )

        self.assertEqual(
            self.metric(record, "Best estimated 1RM")["value"],
            Decimal("86.67"),
        )

        self.assertEqual(
            self.metric(record, "Best single-set volume")["value"],
            Decimal("650.00"),
        )

        self.assertEqual(
            self.metric(record, "Most reps in one set")["value"],
            10,
        )

    def test_unfinished_workouts_are_excluded(self):
        self.log(self.completed, self.bench, 1, "60.00", 8)
        self.log(self.active, self.bench, 1, "150.00", 8)

        record = self.get_record("Bench Press")

        self.assertEqual(
            self.metric(record, "Heaviest weight")["value"],
            Decimal("60.00"),
        )

    def test_warmup_sets_are_excluded(self):
        self.log(self.completed, self.bench, 1, "60.00", 8)
        self.log(
            self.completed, self.bench, 2,
            "150.00", 9, warmup=True,
        )

        record = self.get_record("Bench Press")

        self.assertEqual(
            self.metric(record, "Heaviest weight")["value"],
            Decimal("60.00"),
        )

        self.assertEqual(
            self.metric(record, "Most reps in one set")["value"],
            8,
        )

    def test_other_users_records_are_private(self):
        self.log(
            self.other_session,
            self.other_bench,
            1,
            "200.00",
            5,
        )

        self.assertEqual(
            get_user_personal_records(self.user),
            [],
        )

        response = self.client.get(
            reverse("record_list")
        )

        self.assertNotContains(
            response,
            "Private Bench Press",
        )

    def test_bodyweight_repetition_record(self):
        pushup = Exercise.objects.create(
            user=self.user,
            name="Push-up",
            muscle_group="chest",
            equipment="bodyweight",
        )

        self.log(
            self.completed, pushup, 1, "0.00", 20
        )

        record = self.get_record("Push-up")

        self.assertIsNone(
            self.metric(record, "Heaviest weight")
        )

        self.assertIsNone(
            self.metric(record, "Best estimated 1RM")
        )

        self.assertIsNone(
            self.metric(record, "Best single-set volume")
        )

        self.assertEqual(
            self.metric(record, "Most reps in one set")["value"],
            20,
        )

    def test_high_reps_do_not_generate_e1rm(self):
        self.log(
            self.completed, self.bench, 1, "40.00", 12
        )

        record = self.get_record("Bench Press")

        self.assertIsNone(
            self.metric(record, "Best estimated 1RM")
        )

        self.assertEqual(
            self.metric(record, "Heaviest weight")["value"],
            Decimal("40.00"),
        )

    def test_records_are_separate_for_each_exercise(self):
        squat = Exercise.objects.create(
            user=self.user,
            name="Squat",
            muscle_group="legs",
            equipment="barbell",
        )

        self.log(self.completed, self.bench, 1, "60.00", 8)
        self.log(self.completed, squat, 1, "100.00", 5)

        records = get_user_personal_records(self.user)

        self.assertEqual(len(records), 2)

        self.assertEqual(
            {r["exercise_name"] for r in records},
            {"Bench Press", "Squat"},
        )

    def test_equal_records_keep_earliest_workout(self):
        self.log(self.completed, self.bench, 1, "70.00", 6)

        later = WorkoutSession.objects.create(
            user=self.user,
            title="Later Push Day",
            started_at=self.now - timedelta(minutes=40),
            completed_at=self.now - timedelta(minutes=10),
        )

        self.log(later, self.bench, 1, "70.00", 6)

        record = self.get_record("Bench Press")

        self.assertEqual(
            self.metric(record, "Heaviest weight")["session_id"],
            self.completed.pk,
        )

    def test_page_links_to_source_workout(self):
        self.log(self.completed, self.bench, 1, "70.00", 6)

        response = self.client.get(
            reverse("record_list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bench Press")
        self.assertContains(response, "70.00 kg")

        self.assertContains(
            response,
            reverse(
                "session_detail",
                args=[self.completed.pk],
            ),
        )
