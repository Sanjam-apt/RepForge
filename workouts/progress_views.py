
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from .models import Exercise
from .progress import get_exercise_progress


@login_required
def progress_page(request):
    exercises = Exercise.objects.filter(
        user=request.user
    ).order_by("name")

    selected_exercise = exercises.first()

    requested_id = request.GET.get("exercise")

    if requested_id is not None:
        try:
            exercise_id = int(requested_id)
        except (TypeError, ValueError):
            raise Http404("Invalid exercise ID.")

        selected_exercise = get_object_or_404(
            exercises,
            pk=exercise_id,
        )

    progress = None

    if selected_exercise is not None:
        progress = get_exercise_progress(
            request.user,
            selected_exercise,
        )

    return render(
        request,
        "workouts/progress.html",
        {
            "exercises": exercises,
            "selected_exercise": selected_exercise,
            "progress": progress,
        },
    )
