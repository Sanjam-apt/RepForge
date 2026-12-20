
from collections import defaultdict
from decimal import Decimal

from django.db.models import OuterRef, Subquery

from .models import Exercise, WorkoutSession, WorkoutSet
from .services import estimate_one_rep_max


def summarize_exercise_sets(workout_sets):
    """Summarize working sets for a single exercise."""

    working_sets = [
        workout_set
        for workout_set in workout_sets
        if not workout_set.is_warmup
    ]

    if not working_sets:
        return None

    volume = sum(
        (
            workout_set.weight_kg * workout_set.reps
            for workout_set in working_sets
        ),
        Decimal("0.00"),
    )

    total_reps = sum(
        workout_set.reps
        for workout_set in working_sets
    )

    positive_weights = [
        workout_set.weight_kg
        for workout_set in working_sets
        if workout_set.weight_kg > 0
    ]

    top_weight = (
        max(positive_weights)
        if positive_weights
        else None
    )

    estimates = []

    for workout_set in working_sets:
        estimate = estimate_one_rep_max(
            workout_set.weight_kg,
            workout_set.reps,
        )

        if estimate is not None:
            estimates.append(estimate)

    return {
        "volume": volume,
        "top_weight": top_weight,
        "total_reps": total_reps,
        "best_e1rm": (
            max(estimates) if estimates else None
        ),
    }


def make_comparison_row(label, current, previous, unit):
    """Format a progression metric for the template."""

    def display(value):
        if value is None:
            return "N/A"

        if unit == "kg":
            return f"{value:.2f} kg"

        return f"{value} reps"

    if current is None or previous is None:
        change = "N/A"
        trend = "unavailable"
    else:
        difference = current - previous

        if difference > 0:
            trend = "higher"
        elif difference < 0:
            trend = "lower"
        else:
            trend = "same"

        if difference == 0:
            change = "No change"
        elif unit == "kg":
            change = f"{difference:+.2f} kg"
        else:
            change = f"{difference:+d} reps"

    return {
        "label": label,
        "current": display(current),
        "previous": display(previous),
        "change": change,
        "trend": trend,
    }


def get_exercise_comparisons(session, workout_sets):
    """
    Compare all current exercises with their most recent
    eligible completed sessions.

    The historical lookup uses up to 3 queries total
    rather than 2 queries per exercise.
    """

    current_by_exercise = defaultdict(list)

    for workout_set in workout_sets:
        if not workout_set.is_warmup:
            current_by_exercise[
                workout_set.exercise_id
            ].append(workout_set)

    if not current_by_exercise:
        return []

    exercise_ids = list(current_by_exercise.keys())

    # Query 1: Find the previous completed session ID
    # for every current exercise in a single operation.

    previous_session_subquery = (
        WorkoutSet.objects.filter(
            exercise_id=OuterRef("pk"),
            session__user_id=session.user_id,
            session__completed_at__isnull=False,
            session__completed_at__lte=session.started_at,
            is_warmup=False,
        )
        .exclude(session_id=session.pk)
        .order_by(
            "-session__completed_at",
            "-session_id",
        )
        .values("session_id")[:1]
    )

    previous_ids_by_exercise = dict(
        Exercise.objects.filter(
            user_id=session.user_id,
            pk__in=exercise_ids,
        )
        .annotate(
            previous_session_id=Subquery(
                previous_session_subquery
            )
        )
        .values_list("pk", "previous_session_id")
    )

    previous_session_ids = {
        session_id
        for session_id in previous_ids_by_exercise.values()
        if session_id is not None
    }

    previous_sessions = {}
    previous_sets_by_pair = defaultdict(list)

    if previous_session_ids:

        # Query 2: Load the chosen session objects.

        previous_sessions = (
            WorkoutSession.objects.filter(
                user_id=session.user_id
            ).in_bulk(previous_session_ids)
        )

        # Query 3: Load all relevant previous working sets.
        # Group by exercise AND session to avoid mixing
        # two different workouts.

        previous_sets = (
            WorkoutSet.objects.filter(
                session_id__in=previous_session_ids,
                exercise_id__in=exercise_ids,
                session__user_id=session.user_id,
                is_warmup=False,
            )
            .select_related("exercise")
        )

        for workout_set in previous_sets:
            key = (
                workout_set.exercise_id,
                workout_set.session_id,
            )

            previous_sets_by_pair[key].append(
                workout_set
            )

    comparisons = []

    metrics = [
        ("Top weight", "top_weight", "kg"),
        ("Working volume", "volume", "kg"),
        ("Estimated 1RM", "best_e1rm", "kg"),
        ("Total reps", "total_reps", "reps"),
    ]

    for exercise_id, current_sets in (
        current_by_exercise.items()
    ):

        previous_id = previous_ids_by_exercise.get(
            exercise_id
        )

        previous_session = previous_sessions.get(
            previous_id
        )

        rows = []

        if previous_session is not None:

            previous_sets = previous_sets_by_pair[
                (exercise_id, previous_id)
            ]

            current_summary = summarize_exercise_sets(
                current_sets
            )

            previous_summary = summarize_exercise_sets(
                previous_sets
            )

            if previous_summary is not None:
                for label, key, unit in metrics:
                    rows.append(
                        make_comparison_row(
                            label,
                            current_summary[key],
                            previous_summary[key],
                            unit,
                        )
                    )

        comparisons.append({
            "exercise_name": (
                current_sets[0].exercise.name
            ),
            "previous_session": previous_session,
            "rows": rows,
        })

    return comparisons
