
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, Prefetch
from django.utils import timezone

from .models import WorkoutSession, WorkoutSet
from .services import calculate_session_metrics


def get_dashboard_context(user):
    """
    Build dashboard statistics for the authenticated user.

    Weekly metrics include sessions completed during
    the current calendar week in Django's timezone.
    """

    today = timezone.localdate()

    week_start = today - timedelta(
        days=today.weekday()
    )

    next_week_start = week_start + timedelta(days=7)

    start_dt = timezone.make_aware(
        datetime.combine(week_start, time.min)
    )

    end_dt = timezone.make_aware(
        datetime.combine(next_week_start, time.min)
    )

    completed_this_week = (
        WorkoutSession.objects
        .filter(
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
                to_attr="dashboard_sets",
            )
        )
    )

    weekly_workouts = 0
    weekly_working_sets = 0
    weekly_volume = Decimal("0.00")
    total_seconds = 0

    for session in completed_this_week:
        weekly_workouts += 1

        metrics = calculate_session_metrics(
            session.dashboard_sets
        )

        weekly_working_sets += (
            metrics["working_set_count"]
        )

        weekly_volume += metrics["training_volume"]

        duration = (
            session.completed_at - session.started_at
        ).total_seconds()

        total_seconds += max(0, duration)

    total_minutes = int(total_seconds // 60)

    hours, minutes = divmod(total_minutes, 60)

    if hours:
        duration_label = f"{hours}h {minutes}m"
    else:
        duration_label = f"{minutes}m"

    active_sessions = (
        WorkoutSession.objects
        .filter(
            user=user,
            completed_at__isnull=True,
        )
        .annotate(set_count=Count("sets"))
        .order_by("-started_at")[:3]
    )

    recent_sessions = (
        WorkoutSession.objects
        .filter(
            user=user,
            completed_at__isnull=False,
        )
        .annotate(set_count=Count("sets"))
        .order_by("-completed_at", "-pk")[:5]
    )

    return {
        "week_start": week_start,
        "week_end": next_week_start - timedelta(days=1),
        "weekly_workout_count": weekly_workouts,
        "weekly_working_sets": weekly_working_sets,
        "weekly_volume": weekly_volume,
        "weekly_duration": duration_label,
        "active_sessions": active_sessions,
        "recent_sessions": recent_sessions,
    }
