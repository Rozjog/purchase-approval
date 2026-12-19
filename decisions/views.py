from django.contrib.auth.decorators import login_required
from django.db.models import F
from django.shortcuts import get_object_or_404, render

from purchase_requests.models import Request

from .models import Decision


@login_required
def decisions(request):
    history = (
        Request.objects.history_for(request.user)
        .select_related("employee")
        .prefetch_related("approvals__employee", "approvals__decisions")
        .order_by(F("closed_at").desc(nulls_last=True), "-pk")
    )
    return render(
        request, "decisions/decision_list.html", {"history": history}
    )


@login_required
def decision_detail(request, decision_id):
    decision = get_object_or_404(
        Decision.objects.select_related(
            "approval__request", "approval__employee"
        ),
        approval__request__in=Request.objects.history_for(request.user),
        pk=decision_id,
    )
    return render(request, "decisions/decision_detail.html", {
        "decision": decision,
    })
