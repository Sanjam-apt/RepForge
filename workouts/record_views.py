
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .records import get_user_personal_records


@login_required
def record_list(request):
    records = get_user_personal_records(
        request.user
    )

    return render(
        request,
        "workouts/record_list.html",
        {"records": records},
    )
