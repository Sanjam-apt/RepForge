
from .models import WorkoutSet
from .services import estimate_one_rep_max


def make_achievement(value, workout_set):
    """Store the value and the set where it was achieved."""

    return {
        "value": value,
        "session_id": workout_set.session_id,
        "completed_at": workout_set.session.completed_at,
        "weight_kg": workout_set.weight_kg,
        "reps": workout_set.reps,
    }


def update_record(record, key, value, workout_set):
    """Keep a new achievement only when it exceeds the best."""

    if value is None:
        return

    previous = record[key]

    if previous is None or value > previous["value"]:
        record[key] = make_achievement(
            value,
            workout_set,
        )


def get_user_personal_records(user):
    """
    Calculate all-time records for one user.

    Only completed workouts and non-warm-up sets count.
    Equal records retain their earliest occurrence.
    """

    workout_sets = (
        WorkoutSet.objects
        .filter(
            session__user=user,
            session__completed_at__isnull=False,
            is_warmup=False,
        )
        .select_related("exercise", "session")
        .order_by(
            "exercise__name",
            "exercise_id",
            "session__completed_at",
            "session_id",
            "set_number",
            "pk",
        )
    )

    exercise_records = {}

    for workout_set in workout_sets:
        exercise_id = workout_set.exercise_id

        if exercise_id not in exercise_records:
            exercise_records[exercise_id] = {
                "exercise_name": workout_set.exercise.name,
                "top_weight": None,
                "best_e1rm": None,
                "best_set_volume": None,
                "max_reps": None,
            }

        record = exercise_records[exercise_id]

        weight = workout_set.weight_kg
        reps = workout_set.reps

        # External-load records require positive weight.
        if weight > 0:
            update_record(
                record,
                "top_weight",
                weight,
                workout_set,
            )

            update_record(
                record,
                "best_set_volume",
                weight * reps,
                workout_set,
            )

        estimate = estimate_one_rep_max(
            weight,
            reps,
        )

        update_record(
            record,
            "best_e1rm",
            estimate,
            workout_set,
        )

        update_record(
            record,
            "max_reps",
            reps,
            workout_set,
        )

    results = []

    for record in exercise_records.values():
        results.append({
            "exercise_name": record["exercise_name"],
            "metrics": [
                {
                    "label": "Heaviest weight",
                    "unit": "kg",
                    "entry": record["top_weight"],
                },
                {
                    "label": "Best estimated 1RM",
                    "unit": "kg",
                    "entry": record["best_e1rm"],
                },
                {
                    "label": "Best single-set volume",
                    "unit": "kg",
                    "entry": record["best_set_volume"],
                },
                {
                    "label": "Most reps in one set",
                    "unit": "reps",
                    "entry": record["max_reps"],
                },
            ],
        })

    return results
