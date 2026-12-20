
from django.db import transaction
from django.db.models import F, Max

from .models import WorkoutSession, WorkoutSet


class SessionNotEditable(Exception):
    """The session is closed or not owned by this user."""


def lock_active_session(session_id, user_id):
    """
    Check ownership and active status while acquiring
    a database write lock.

    Must be called inside transaction.atomic().
    """

    matched = WorkoutSession.objects.filter(
        pk=session_id,
        user_id=user_id,
        completed_at__isnull=True,
    ).update(notes=F("notes"))

    if matched != 1:
        raise SessionNotEditable(
            "This workout is no longer editable."
        )


@transaction.atomic
def create_logged_set(*, user, session, workout_set):
    """Allocate a set number and save it atomically."""

    lock_active_session(
        session_id=session.pk,
        user_id=user.pk,
    )

    last_number = (
        WorkoutSet.objects.filter(
            session_id=session.pk,
            exercise_id=workout_set.exercise_id,
        )
        .aggregate(last_number=Max("set_number"))
        ["last_number"]
    )

    workout_set.session = session
    workout_set.set_number = (last_number or 0) + 1

    # WorkoutSet.save() performs full_clean(),
    # including the session/exercise ownership check.
    workout_set.save()

    return workout_set


@transaction.atomic
def update_logged_set(*, user, workout_set, values):
    """Update a working set only while its session is active."""

    lock_active_session(
        session_id=workout_set.session_id,
        user_id=user.pk,
    )

    current = WorkoutSet.objects.get(
        pk=workout_set.pk,
        session_id=workout_set.session_id,
    )

    current.weight_kg = values["weight_kg"]
    current.reps = values["reps"]
    current.is_warmup = values["is_warmup"]

    current.save(
        update_fields=[
            "weight_kg",
            "reps",
            "is_warmup",
        ]
    )

    return current


@transaction.atomic
def delete_logged_set(*, user, workout_set):
    """Delete a set only while its session is active."""

    lock_active_session(
        session_id=workout_set.session_id,
        user_id=user.pk,
    )

    deleted_count, _ = WorkoutSet.objects.filter(
        pk=workout_set.pk,
        session_id=workout_set.session_id,
    ).delete()

    return deleted_count > 0
