
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import (
    ListView,
    DetailView,
    CreateView,
    UpdateView,
)

from approvals.models import Approval
from employees.models import Employee
from purchase_approval.utils import DataMixin

from .forms import RequestFilterForm, RequestForm
from .models import Request


class RequestListView(LoginRequiredMixin, DataMixin, ListView):

    model = Request
    template_name = "purchase_requests/request_list.html"
    context_object_name = "requests"

    title_page = "Заявки на закупку"
    ordering = ("id",)
    allow_empty = True

    extra_context = {
        "page_description": (
            "Просмотр, поиск и фильтрация заявок на закупку"
        ),
    }

    def get_queryset(self):
        self.filter_form = RequestFilterForm(
            self.request.GET or None
        )

        self.filter_valid = (
            self.filter_form.is_bound
            and self.filter_form.is_valid()
        )

        self.error = ""

        search = ""
        min_amount = None
        sort = "id"

        if self.filter_valid:
            data = self.filter_form.cleaned_data

            search = data.get("q") or ""
            min_amount = data.get("min_amount")
            sort = data.get("sort") or "id"

        elif self.filter_form.is_bound:
            self.error = (
                "Проверьте корректность параметров фильтрации."
            )

        requests_list = (
            super()
            .get_queryset()
            .accessible_to(self.request.user)
            .created()
            .select_related("employee")
            .annotate(
                has_approvals=Exists(
                    Approval.objects.filter(
                        request_id=OuterRef("pk")
                    )
                )
            )
        )

        if search:
            requests_list = requests_list.filter(
                Q(name__icontains=search)
                | Q(contractor__icontains=search)
            )

        if min_amount is not None:
            requests_list = requests_list.filter(
                amount__gte=min_amount
            )

        sort_fields = {
            "id": "id",
            "name": "name",
            "amount_asc": "amount",
            "amount_desc": "-amount",
        }

        sort_field = sort_fields.get(
            sort,
            self.ordering[0],
        )

        return requests_list.order_by(
            sort_field,
            "id",
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        return self.get_mixin_context(
            context,
            form=self.filter_form,
            error=self.error,
            total_requests=context["paginator"].count,
        )


def visible_requests(user):
    active = Request.objects.accessible_to(user).created()
    return active | Request.objects.history_for(user)


class RequestDetailView(LoginRequiredMixin, DataMixin, DetailView):

    model = Request
    template_name = "purchase_requests/request_detail.html"
    context_object_name = "purchase_request"

    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return visible_requests(self.request.user).select_related(
            "employee"
        ).prefetch_related(
            "approvals__employee", "approvals__decisions"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        return self.get_mixin_context(
            context,
            title=f"Заявка №{self.object.pk}: {self.object.name}",
        )


class RequestCreateView(
    LoginRequiredMixin,
    DataMixin,
    CreateView,
):

    model = Request
    form_class = RequestForm
    template_name = "purchase_requests/request_form.html"
    context_object_name = "purchase_request"

    title_page = "Создание заявки"

    login_url = reverse_lazy("homepage:login")
    success_url = reverse_lazy("purchase_requests:requests")

    def form_valid(self, form):
        employee = Employee.objects.filter(
            user=self.request.user
        ).first()

        if employee is None:
            form.add_error(
                None,
                "Ваша учётная запись не связана с сотрудником.",
            )

            return self.form_invalid(form)

        # Назначаем автора на стороне сервера.
        form.instance.employee = employee

        return super().form_valid(form)


class RequestUpdateView(
    LoginRequiredMixin,
    DataMixin,
    UpdateView,
):

    model = Request
    form_class = RequestForm
    template_name = "purchase_requests/request_form.html"
    context_object_name = "purchase_request"

    title_page = "Редактирование заявки"

    pk_url_kwarg = "request_id"

    @transaction.atomic
    def form_valid(self, form):
        # Пока форма была открыта, менеджер мог принять решение.
        if not self.get_queryset().filter(pk=self.object.pk).update(
            status=Request.Status.CREATED
        ):
            raise Http404
        return super().form_valid(form)

    login_url = reverse_lazy("homepage:login")
    success_url = reverse_lazy("purchase_requests:requests")

    def get_queryset(self):
        return Request.objects.accessible_to(
            self.request.user, "change_request"
        ).created().filter(approvals__isnull=True)


@require_POST
@login_required(login_url="homepage:login")
def request_cancel(request, request_id):

    eligible = Request.objects.accessible_to(
        request.user, "cancel_request"
    ).created().filter(pk=request_id, approvals__isnull=True)
    if not eligible.update(
        status=Request.Status.CANCELLED, closed_at=timezone.now()
    ):
        raise Http404

    return redirect("purchase_requests:requests")


@login_required
def request_detail_by_id(request, request_id):

    purchase_request = get_object_or_404(
        visible_requests(request.user),
        pk=request_id,
    )

    return redirect(
        purchase_request.get_absolute_url()
    )


def statistics(request):

    total_requests = Request.objects.count()

    total_amount = Request.objects.aggregate(
        total=Sum("amount")
    )["total"] or 0

    request_statuses = (
        Request.objects
        .values("status")
        .annotate(requests_count=Count("id"))
        .order_by("-requests_count", "status")
    )

    approval_statuses = (
        Approval.objects
        .values("status")
        .annotate(approvals_count=Count("id"))
        .order_by("-approvals_count", "status")
    )

    top_requests = (
        Request.objects
        .exclude(status=Request.Status.CANCELLED)
        .order_by("-amount", "id")[:5]
    )

    approved_total = (
        Request.objects
        .approved()
        .aggregate(total=Sum("amount"))
    )["total"] or 0

    employee_counts = (
        Employee.objects
        .annotate(requests_count=Count("requests"))
        .order_by("-requests_count", "name")
    )

    context = {
        "total_requests": total_requests,
        "total_amount": total_amount,
        "request_statuses": request_statuses,
        "approval_statuses": approval_statuses,
        "top_requests": top_requests,
        "approved_total": approved_total,
        "employee_counts": employee_counts,
    }

    return render(
        request,
        "purchase_requests/statistics.html",
        context,
    )
