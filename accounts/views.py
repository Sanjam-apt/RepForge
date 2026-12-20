
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import render, redirect

from workouts.dashboard import get_dashboard_context


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = UserCreationForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("dashboard")
    else:
        form = UserCreationForm()

    return render(
        request,
        "accounts/register.html",
        {"form": form},
    )


@login_required
def dashboard(request):
    context = get_dashboard_context(request.user)

    return render(
        request,
        "accounts/dashboard.html",
        context,
    )


from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.http import Http404
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)

from workouts.chart_services import (
    get_strength_chart,
    get_weekly_volume_chart,
)
from workouts.dashboard import get_dashboard_context
from workouts.models import Exercise


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = UserCreationForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("dashboard")
    else:
        form = UserCreationForm()

    return render(
        request,
        "accounts/register.html",
        {"form": form},
    )


@login_required
def dashboard(request):
    context = get_dashboard_context(request.user)

    exercises = Exercise.objects.filter(
        user=request.user
    ).order_by("name")

    selected_exercise = exercises.first()

    requested_id = request.GET.get("exercise")

    if requested_id is not None:
        if not requested_id.isdecimal():
            raise Http404("Exercise not found.")

        selected_exercise = get_object_or_404(
            exercises,
            pk=int(requested_id),
        )

    weekly_chart = get_weekly_volume_chart(
        request.user
    )

    if selected_exercise is not None:
        strength_chart = get_strength_chart(
            request.user,
            selected_exercise,
        )
    else:
        strength_chart = {
            "labels": [],
            "values": [],
        }

    context.update({
        "exercises": exercises,
        "selected_exercise": selected_exercise,
        "weekly_chart": weekly_chart,
        "strength_chart": strength_chart,
    })

    return render(
        request,
        "accounts/dashboard.html",
        context,
    )
