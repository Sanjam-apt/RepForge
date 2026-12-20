
from django import forms

from .models import Exercise, WorkoutSession, WorkoutSet


class ExerciseForm(forms.ModelForm):

    class Meta:
        model = Exercise

        fields = [
            "name",
            "muscle_group",
            "equipment",
            "notes",
        ]

        widgets = {
            "name": forms.TextInput(
                attrs={
                    "placeholder": "e.g. Bench Press",
                }
            ),
            "notes": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Optional exercise notes",
                }
            ),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_name(self):
        name = self.cleaned_data["name"].strip()

        if not name:
            raise forms.ValidationError(
                "Exercise name cannot be empty."
            )

        existing = Exercise.objects.filter(
            user=self.user,
            name__iexact=name,
        ).exclude(pk=self.instance.pk)

        if existing.exists():
            raise forms.ValidationError(
                "You already have an exercise "
                "with this name."
            )

        return name


class WorkoutSessionForm(forms.ModelForm):

    class Meta:
        model = WorkoutSession

        fields = ["title", "notes"]

        widgets = {
            "title": forms.TextInput(
                attrs={
                    "placeholder": (
                        "e.g. Push Day, Pull Day, Leg Day"
                    )
                }
            ),
            "notes": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": (
                        "Optional workout notes"
                    ),
                }
            ),
        }


class WorkoutSetForm(forms.ModelForm):

    class Meta:
        model = WorkoutSet

        fields = [
            "exercise",
            "weight_kg",
            "reps",
            "is_warmup",
        ]

        widgets = {
            "weight_kg": forms.NumberInput(
                attrs={
                    "min": "0",
                    "step": "0.01",
                    "placeholder": "e.g. 60",
                }
            ),
            "reps": forms.NumberInput(
                attrs={
                    "min": "1",
                    "step": "1",
                    "placeholder": "e.g. 10",
                }
            ),
        }

        labels = {
            "weight_kg": "Weight (kg)",
            "reps": "Repetitions",
            "is_warmup": "Warm-up set",
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["exercise"].queryset = (
            Exercise.objects.filter(
                user=user
            ).order_by("name")
        )

        self.fields["exercise"].empty_label = (
            "Select an exercise"
        )


class WorkoutSetEditForm(forms.ModelForm):

    class Meta:
        model = WorkoutSet

        fields = [
            "weight_kg",
            "reps",
            "is_warmup",
        ]

        widgets = {
            "weight_kg": forms.NumberInput(
                attrs={
                    "min": "0",
                    "step": "0.01",
                }
            ),
            "reps": forms.NumberInput(
                attrs={
                    "min": "1",
                    "step": "1",
                }
            ),
        }

        labels = {
            "weight_kg": "Weight (kg)",
            "reps": "Repetitions",
            "is_warmup": "Warm-up set",
        }
