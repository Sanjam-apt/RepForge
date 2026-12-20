
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db.models import Prefetch
from django.utils import timezone

from .models import WorkoutSession, WorkoutSet
from .services import (
    calculate_session_metrics,
    estimate_one_rep_max,
)


def get_weekly_volume_chart(user, today=None):
    """
    Return training volume for the last 8 calendar weeks.

    Uses completed workouts and excludes warm-ups.
    Each week starts on Monday.
    """

    if today is None:
        today = timezone.localdate()

    current_monday = today - timedelta(
        days=today.weekday()
    )

    first_monday = current_monday - timedelta(weeks=7)
    next_monday = current_monday + timedelta(weeks=1)

    tz = timezone.get_current_timezone()

    start_dt = timezone.make_aware(
        datetime.combine(first_monday, time.min),
        tz,
    )

    end_dt = timezone.make_aware(
        datetime.combine(next_monday, time.min),
        tz,
    )

    mondays = [
        first_monday + timedelta(weeks=i)
        for i in range(8)
    ]

    labels = [
        monday.strftime("%d %b")
        for monday in mondays
    ]

    volumes = [Decimal("0.00") for _ in range(8)]

    week_positions = {
        monday: index
        for index, monday in enumerate(mondays)
    }

    sessions = (
        WorkoutSession.objects.filter(
            user=user,
            completed_at__gte=start_dt,
            completed_at__lt=end_dt,
        )
        .prefetch_related(
            Prefetch(
                "sets",
                queryset=WorkoutSet.objects.select_related(
                    "exercise"
                ),
                to_attr="chart_sets",
            )
        )
    )

    for session in sessions:
        finished_date = timezone.localtime(
            session.completed_at,
            tz,
        ).date()

        session_monday = finished_date - timedelta(
            days=finished_date.weekday()
        )

        position = week_positions[session_monday]

        metrics = calculate_session_metrics(
            session.chart_sets
        )

        volumes[position] += metrics["training_volume"]

    return {
        "labels": labels,
        "values": [float(value) for value in volumes],
    }


def get_strength_chart(user, exercise):
    """
    Return the best estimated 1RM for each of
    the last 12 eligible completed sessions.

    Results are ordered oldest to newest.
    """

    workout_sets = (
        WorkoutSet.objects.filter(
            session__user=user,
            exercise=exercise,
            exercise__user=user,
            session__completed_at__isnull=False,
            is_warmup=False,
        )
        .select_related("session")
        .order_by(
            "session__completed_at",
            "session_id",
            "set_number",
            "pk",
        )
    )

    session_bests = {}

    for workout_set in workout_sets:
        estimate = estimate_one_rep_max(
            workout_set.weight_kg,
            workout_set.reps,
        )

        if estimate is None:
            continue

        session_id = workout_set.session_id

        if session_id not in session_bests:
            session_bests[session_id] = {
                "date": timezone.localtime(
                    workout_set.session.completed_at
                ),
                "estimate": estimate,
                "session_id": session_id,
            }

        elif estimate > session_bests[session_id]["estimate"]:
            session_bests[session_id]["estimate"] = estimate

    recent = list(session_bests.values())[-12:]

    return {
        "labels": [
            (
                item["date"].strftime("%d %b %H:%M")
                + f" · #{item['session_id']}"
            )
            for item in recent
        ],
        "values": [
            float(item["estimate"])
            for item in recent
        ],
    }
