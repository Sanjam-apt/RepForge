
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Exercise(models.Model):

    class MuscleGroup(models.TextChoices):
        CHEST = "chest", "Chest"
        BACK = "back", "Back"
        SHOULDERS = "shoulders", "Shoulders"
        BICEPS = "biceps", "Biceps"
        TRICEPS = "triceps", "Triceps"
        LEGS = "legs", "Legs"
        CORE = "core", "Core"
        FULL_BODY = "full_body", "Full Body"

    class Equipment(models.TextChoices):
        BARBELL = "barbell", "Barbell"
        DUMBBELL = "dumbbell", "Dumbbell"
        MACHINE = "machine", "Machine"
        CABLE = "cable", "Cable"
        BODYWEIGHT = "bodyweight", "Bodyweight"
        KETTLEBELL = "kettlebell", "Kettlebell"
        OTHER = "other", "Other"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="exercises",
    )

    name = models.CharField(max_length=100)

    muscle_group = models.CharField(
        max_length=20,
        choices=MuscleGroup.choices,
    )

    equipment = models.CharField(
        max_length=20,
        choices=Equipment.choices,
    )

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["name"]

        constraints = [
            models.UniqueConstraint(
                fields=["user", "name"],
                name="unique_exercise_per_user",
            )
        ]

    def __str__(self):
        return self.name


class WorkoutSession(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="workout_sessions",
    )

    title = models.CharField(max_length=100)

    started_at = models.DateTimeField(
        default=timezone.now
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(completed_at__isnull=True)
                    | models.Q(
                        completed_at__gte=models.F("started_at")
                    )
                ),
                name="session_valid_completion_time",
            )
        ]

    def __str__(self):
        return self.title


class WorkoutSet(models.Model):

    session = models.ForeignKey(
        WorkoutSession,
        on_delete=models.CASCADE,
        related_name="sets",
    )

    exercise = models.ForeignKey(
        Exercise,
        on_delete=models.PROTECT,
        related_name="workout_sets",
    )

    set_number = models.PositiveSmallIntegerField()

    reps = models.PositiveSmallIntegerField()

    weight_kg = models.DecimalField(
        max_digits=6,
        decimal_places=2,
    )

    is_warmup = models.BooleanField(default=False)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["session_id", "exercise_id", "set_number"]

        constraints = [
            models.UniqueConstraint(
                fields=["session", "exercise", "set_number"],
                name="unique_workout_set_number",
            ),
            models.CheckConstraint(
                condition=models.Q(set_number__gte=1),
                name="set_number_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(reps__gte=1),
                name="set_reps_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(weight_kg__gte=0),
                name="set_weight_nonnegative",
            ),
        ]

    def clean(self):
        super().clean()

        if self.session_id and self.exercise_id:
            if self.session.user_id != self.exercise.user_id:
                raise ValidationError({
                    "exercise": (
                        "The exercise and workout session "
                        "must belong to the same user."
                    )
                })

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.exercise.name} - "
            f"Set {self.set_number}"
        )
