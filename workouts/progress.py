
from decimal import Decimal

from django.utils import timezone

from .models import WorkoutSet
from .services import estimate_one_rep_max


def get_exercise_progress(user, exercise, history_limit=12):
    """
    Build lifetime statistics and recent session trends
    for one user's exercise.

    Only completed workouts and working sets count.
    """

    workout_sets = (
        WorkoutSet.objects
        .filter(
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

    sessions = {}

    for workout_set in workout_sets:
        session_id = workout_set.session_id

        if session_id not in sessions:
            sessions[session_id] = {
                "session_id": session_id,
                "title": workout_set.session.title,
                "completed_at": (
                    workout_set.session.completed_at
                ),
                "set_count": 0,
                "total_reps": 0,
                "volume": Decimal("0.00"),
                "top_weight": None,
                "best_e1rm": None,
            }

        summary = sessions[session_id]

        summary["set_count"] += 1
        summary["total_reps"] += workout_set.reps

        summary["volume"] += (
            workout_set.weight_kg * workout_set.reps
        )

        if workout_set.weight_kg > 0:
            previous_top = summary["top_weight"]

            if (
                previous_top is None
                or workout_set.weight_kg > previous_top
            ):
                summary["top_weight"] = (
                    workout_set.weight_kg
                )

        estimate = estimate_one_rep_max(
            workout_set.weight_kg,
            workout_set.reps,
        )

        if estimate is not None:
            previous_best = summary["best_e1rm"]

            if (
                previous_best is None
                or estimate > previous_best
            ):
                summary["best_e1rm"] = estimate

    all_sessions = list(sessions.values())
    recent_sessions = all_sessions[-history_limit:]

    eligible_estimates = [
        item["best_e1rm"]
        for item in all_sessions
        if item["best_e1rm"] is not None
    ]

    best_e1rm = (
        max(eligible_estimates)
        if eligible_estimates
        else None
    )

    change_label = None
    change_trend = "unavailable"

    if len(eligible_estimates) >= 2:
        change = (
            eligible_estimates[-1]
            - eligible_estimates[-2]
        )

        change_label = f"{change:+.2f} kg"

        if change > 0:
            change_trend = "higher"
        elif change < 0:
            change_trend = "lower"
        else:
            change_trend = "same"

    labels = [
        (
            timezone.localtime(
                item["completed_at"]
            ).strftime("%d %b")
            + f" #{item['session_id']}"
        )
        for item in recent_sessions
    ]

    return {
        "completed_sessions": len(all_sessions),
        "all_time_volume": sum(
            (
                item["volume"]
                for item in all_sessions
            ),
            Decimal("0.00"),
        ),
        "best_e1rm": best_e1rm,
        "change_label": change_label,
        "change_trend": change_trend,
        "history": list(reversed(recent_sessions)),
        "volume_chart": {
            "labels": labels,
            "values": [
                float(item["volume"])
                for item in recent_sessions
            ],
        },
        "strength_chart": {
            "labels": labels,
            "values": [
                (
                    float(item["best_e1rm"])
                    if item["best_e1rm"] is not None
                    else None
                )
                for item in recent_sessions
            ],
        },
    }
