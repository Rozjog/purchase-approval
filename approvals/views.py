from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from decisions.models import Decision
from purchase_requests.models import Request
from users.decorators import manager_required

from .models import Approval


def pending_requests(user):
    return (
        Request.objects.created()
        .exclude(employee__user=user)
        .exclude(approvals__decisions__isnull=False)
        .select_related("employee")
    )


@manager_required
def approvals(request):
    return render(request, "approvals/approval_list.html", {
        "requests": pending_requests(request.user),
    })


@manager_required
@require_POST
def review(request, request_id):
    result = {
        "approve": Request.Status.APPROVED,
        "reject": Request.Status.REJECTED,
    }.get(request.POST.get("action"))
    if not result:
        return HttpResponseBadRequest("Выберите решение.")
    employee = getattr(request.user, "employee_profile", None)
    if employee is None:
        raise PermissionDenied

    item = get_object_or_404(pending_requests(request.user), pk=request_id)
    approval = Approval(request=item, employee=employee)
    if not approval.can_approve():
        raise PermissionDenied

    with transaction.atomic():
        # Только первый менеджер может завершить рассмотрение.
        pending = pending_requests(request.user).filter(pk=item.pk)
        if not pending.update(status=result, closed_at=timezone.now()):
            raise Http404
        existing = item.approvals.filter(employee=employee).first()
        if existing:
            approval = existing
        approval.status = result
        approval.save()
        Decision.objects.create(
            approval=approval,
            result=result,
            comment=request.POST.get("comment", "").strip(),
        )
    return redirect("decisions:decisions")


@manager_required
def approval_detail(request, approval_id):
    approval = get_object_or_404(
        Approval.objects.select_related("request", "employee"),
        pk=approval_id,
    )
    return render(request, "approvals/approval_detail.html", {
        "approval": approval,
    })
