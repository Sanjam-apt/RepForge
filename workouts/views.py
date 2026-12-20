
from django.contrib.auth.decorators import login_required
from django.db.models.deletion import ProtectedError
from django.shortcuts import render, redirect, get_object_or_404

from .forms import ExerciseForm
from .models import Exercise


@login_required
def exercise_list(request):
    exercises = Exercise.objects.filter(
        user=request.user
    )

    search_query = request.GET.get("q", "").strip()
    muscle = request.GET.get("muscle_group", "")
    equipment = request.GET.get("equipment", "")

    if search_query:
        exercises = exercises.filter(
            name__icontains=search_query
        )

    if muscle in Exercise.MuscleGroup.values:
        exercises = exercises.filter(
            muscle_group=muscle
        )

    if equipment in Exercise.Equipment.values:
        exercises = exercises.filter(
            equipment=equipment
        )

    context = {
        "exercises": exercises,
        "search_query": search_query,
        "selected_muscle": muscle,
        "selected_equipment": equipment,
        "muscle_groups": Exercise.MuscleGroup.choices,
        "equipment_choices": Exercise.Equipment.choices,
    }

    return render(
        request,
        "workouts/exercise_list.html",
        context,
    )


@login_required
def exercise_create(request):

    if request.method == "POST":
        form = ExerciseForm(
            request.POST,
            user=request.user,
        )

        if form.is_valid():
            exercise = form.save(commit=False)
            exercise.user = request.user
            exercise.save()

            return redirect("exercise_list")

    else:
        form = ExerciseForm(user=request.user)

    return render(
        request,
        "workouts/exercise_form.html",
        {"form": form},
    )


@login_required
def exercise_edit(request, pk):
    exercise = get_object_or_404(
        Exercise,
        pk=pk,
        user=request.user,
    )

    if request.method == "POST":
        form = ExerciseForm(
            request.POST,
            instance=exercise,
            user=request.user,
        )

        if form.is_valid():
            form.save()
            return redirect("exercise_list")

    else:
        form = ExerciseForm(
            instance=exercise,
            user=request.user,
        )

    return render(
        request,
        "workouts/exercise_form.html",
        {
            "form": form,
            "exercise": exercise,
        },
    )


@login_required
def exercise_delete(request, pk):
    exercise = get_object_or_404(
        Exercise,
        pk=pk,
        user=request.user,
    )

    if request.method == "POST":
        try:
            exercise.delete()
        except ProtectedError:
            return render(
                request,
                "workouts/exercise_confirm_delete.html",
                {
                    "exercise": exercise,
                    "error": (
                        "This exercise cannot be deleted "
                        "because it has logged workout sets."
                    ),
                },
                status=409,
            )

        return redirect("exercise_list")

    return render(
        request,
        "workouts/exercise_confirm_delete.html",
        {"exercise": exercise},
    )
