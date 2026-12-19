
from django.shortcuts import get_object_or_404, render

from decisions.models import Decision
from users.decorators import manager_required


@manager_required
def decisions(request):
    decisions_list = Decision.objects.select_related(
        "approval__request", "approval__employee"
    ).order_by("-id")

    context = {
        "decisions": decisions_list,
    }

    return render(
        request,
        "decisions/decision_list.html",
        context,
    )


@manager_required
def decision_detail(request, decision_id):
    decision = get_object_or_404(
        Decision.objects.select_related(
            "approval__request", "approval__employee"
        ),
        pk=decision_id,
    )

    context = {
        "decision": decision,
    }

    return render(
        request,
        "decisions/decision_detail.html",
        context,
    )
