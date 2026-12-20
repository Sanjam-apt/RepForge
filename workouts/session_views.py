
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)
from django.utils import timezone
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
)

from .forms import (
    WorkoutSessionForm,
    WorkoutSetForm,
    WorkoutSetEditForm,
)
from .models import WorkoutSession, WorkoutSet
from .services import calculate_session_metrics
from .progression import get_exercise_comparisons

from .set_services import (
    SessionNotEditable,
    create_logged_set,
    update_logged_set,
    delete_logged_set,
)

def format_duration(started_at, completed_at):
    """Return a readable duration for a completed workout."""

    if completed_at is None:
        return None

    total_minutes = max(
        0,
        int(
            (completed_at - started_at).total_seconds()
            // 60
        ),
    )

    hours, minutes = divmod(total_minutes, 60)

    if hours:
        return f"{hours}h {minutes}m"

    return f"{minutes}m"


@login_required
def session_list(request):
    sessions = (
        WorkoutSession.objects
        .filter(user=request.user)
        .annotate(set_count=Count("sets"))
        .order_by("-started_at")
    )

    active_sessions = []
    completed_sessions = []

    for session in sessions:
        if session.completed_at is None:
            active_sessions.append(session)
        else:
            session.duration_label = format_duration(
                session.started_at,
                session.completed_at,
            )
            completed_sessions.append(session)

    return render(
        request,
        "workouts/session_list.html",
        {
            "active_sessions": active_sessions,
            "completed_sessions": completed_sessions,
        },
    )


@login_required
def session_create(request):
    if request.method == "POST":
        form = WorkoutSessionForm(request.POST)

        if form.is_valid():
            session = form.save(commit=False)
            session.user = request.user
            session.save()

            return redirect(
                "session_detail",
                pk=session.pk,
            )
    else:
        form = WorkoutSessionForm()

    return render(
        request,
        "workouts/session_form.html",
        {"form": form},
    )



def render_session_detail(request, session, form=None):

    if form is None and session.completed_at is None:
        form = WorkoutSetForm(user=request.user)

    workout_sets = list(
        session.sets.select_related("exercise")
        .order_by("exercise__name", "set_number")
    )

    duration_label = format_duration(
        session.started_at,
        session.completed_at,
    )

    # Calculate metrics using our reusable service.
    metrics = calculate_session_metrics(workout_sets)
    progress_comparisons = get_exercise_comparisons(
    session,
    workout_sets,
    )

    return render(
        request,
        "workouts/session_detail.html",
        {
            "session": session,
            "workout_sets": workout_sets,
            "set_form": form,
            "set_count": len(workout_sets),
            "duration_label": duration_label,
            **metrics,
            "progress_comparisons": progress_comparisons,
        },
    )


@login_required
def session_detail(request, pk):
    session = get_object_or_404(
        WorkoutSession,
        pk=pk,
        user=request.user,
    )

    return render_session_detail(
        request,
        session,
    )


@login_required
@require_POST
def session_finish(request, pk):
    session = get_object_or_404(
        WorkoutSession,
        pk=pk,
        user=request.user,
    )

    # Repeated clicks must not overwrite the finish time.
    if session.completed_at is not None:
        return redirect(
            "session_detail",
            pk=session.pk,
        )

    finished_at = timezone.now()

    if finished_at < session.started_at:
        return HttpResponse(
            "Cannot finish a workout before its start time.",
            status=409,
        )

    # Only finish an unfinished session.
    WorkoutSession.objects.filter(
        pk=session.pk,
        user=request.user,
        completed_at__isnull=True,
        started_at__lte=finished_at,
    ).update(
        completed_at=finished_at
    )

    return redirect(
        "session_detail",
        pk=session.pk,
    )



@login_required
@require_POST
def set_create(request, pk):
    session = get_object_or_404(
        WorkoutSession,
        pk=pk,
        user=request.user,
    )

    if session.completed_at is not None:
        return HttpResponseForbidden(
            "Cannot add sets to a completed workout."
        )

    form = WorkoutSetForm(
        request.POST,
        user=request.user,
    )

    if form.is_valid():
        workout_set = form.save(commit=False)

        try:
            create_logged_set(
                user=request.user,
                session=session,
                workout_set=workout_set,
            )
        except SessionNotEditable:
            return HttpResponseForbidden(
                "This workout is no longer editable."
            )

        return redirect(
            "session_detail",
            pk=session.pk,
        )

    return render_session_detail(
        request,
        session,
        form=form,
    )



@login_required
@require_http_methods(["GET", "POST"])
def set_edit(request, pk, set_pk):
    workout_set = get_object_or_404(
        WorkoutSet.objects.select_related(
            "session",
            "exercise",
        ),
        pk=set_pk,
        session_id=pk,
        session__user=request.user,
    )

    session = workout_set.session

    if session.completed_at is not None:
        return HttpResponseForbidden(
            "Completed workouts cannot be edited."
        )

    if request.method == "POST":
        form = WorkoutSetEditForm(
            request.POST,
            instance=workout_set,
        )

        if form.is_valid():
            try:
                update_logged_set(
                    user=request.user,
                    workout_set=workout_set,
                    values=form.cleaned_data,
                )
            except SessionNotEditable:
                return HttpResponseForbidden(
                    "This workout is no longer editable."
                )
            except WorkoutSet.DoesNotExist:
                return HttpResponse(
                    "This set no longer exists.",
                    status=404,
                )

            return redirect(
                "session_detail",
                pk=session.pk,
            )
    else:
        form = WorkoutSetEditForm(
            instance=workout_set,
        )

    return render(
        request,
        "workouts/set_edit.html",
        {
            "form": form,
            "session": session,
            "workout_set": workout_set,
        },
    )



@login_required
@require_POST
def set_delete(request, pk, set_pk):
    workout_set = get_object_or_404(
        WorkoutSet.objects.select_related("session"),
        pk=set_pk,
        session_id=pk,
        session__user=request.user,
    )

    if workout_set.session.completed_at is not None:
        return HttpResponseForbidden(
            "Completed workouts cannot be changed."
        )

    try:
        delete_logged_set(
            user=request.user,
            workout_set=workout_set,
        )
    except SessionNotEditable:
        return HttpResponseForbidden(
            "This workout is no longer editable."
        )

    return redirect(
        "session_detail",
        pk=pk,
    )

