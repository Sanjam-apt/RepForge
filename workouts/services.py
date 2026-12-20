
from decimal import Decimal, ROUND_HALF_UP


TWO_DECIMAL_PLACES = Decimal("0.01")


def estimate_one_rep_max(weight_kg: Decimal, reps: int):
    """
    Estimate 1RM using the Epley formula.

    Only working sets with positive weight and
    between 1 and 10 reps are supported.

    Returns Decimal or None.
    """

    if weight_kg <= 0 or not 1 <= reps <= 10:
        return None

    # A single completed rep is an actual logged lift.
    if reps == 1:
        return weight_kg.quantize(
            TWO_DECIMAL_PLACES,
            rounding=ROUND_HALF_UP,
        )

    estimated_max = weight_kg * (
        Decimal("1")
        + Decimal(reps) / Decimal("30")
    )

    return estimated_max.quantize(
        TWO_DECIMAL_PLACES,
        rounding=ROUND_HALF_UP,
    )


def calculate_session_metrics(workout_sets):
    """
    Calculate metrics for one workout session.

    Warm-up sets are excluded from working volume
    and estimated 1RM calculations.
    """

    training_volume = Decimal("0.00")
    working_set_count = 0
    best_estimates = {}

    for workout_set in workout_sets:

        if workout_set.is_warmup:
            continue

        working_set_count += 1

        training_volume += (
            workout_set.weight_kg * workout_set.reps
        )

        estimated_max = estimate_one_rep_max(
            workout_set.weight_kg,
            workout_set.reps,
        )

        if estimated_max is None:
            continue

        exercise_id = workout_set.exercise_id

        previous_best = best_estimates.get(exercise_id)

        if (
            previous_best is None
            or estimated_max > previous_best["estimated_1rm"]
        ):
            best_estimates[exercise_id] = {
                "exercise_name": workout_set.exercise.name,
                "estimated_1rm": estimated_max,
            }

    return {
        "training_volume": training_volume.quantize(
            TWO_DECIMAL_PLACES
        ),
        "working_set_count": working_set_count,
        "best_estimates": list(best_estimates.values()),
    }
