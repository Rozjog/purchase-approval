
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Exists, OuterRef, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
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


class RequestListView(DataMixin, ListView):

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
        employee = ""
        min_amount = None
        status = ""
        sort = "id"

        if self.filter_valid:
            data = self.filter_form.cleaned_data

            search = data.get("q") or ""
            employee = data.get("employee") or ""
            min_amount = data.get("min_amount")
            status = data.get("status") or ""
            sort = data.get("sort") or "id"

        elif self.filter_form.is_bound:
            self.error = (
                "Проверьте корректность параметров фильтрации."
            )

        requests_list = (
            super()
            .get_queryset()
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

        if employee:
            requests_list = requests_list.filter(
                employee__name__icontains=employee
            )

        if min_amount is not None:
            requests_list = requests_list.filter(
                amount__gte=min_amount
            )

        if status:
            requests_list = requests_list.filter(
                status=status
            )

        sort_fields = {
            "id": "id",
            "name": "name",
            "amount_asc": "amount",
            "amount_desc": "-amount",
            "employee": "employee__name",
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


class RequestDetailView(DataMixin, DetailView):

    model = Request
    template_name = "purchase_requests/request_detail.html"
    context_object_name = "purchase_request"

    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return Request.objects.select_related("employee")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        return self.get_mixin_context(
            context,
            title=f"Заявка №{self.object.pk}: {self.object.name}",
        )


class RequestCreateView(
    DataMixin,
    LoginRequiredMixin,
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
    DataMixin,
    LoginRequiredMixin,
    UpdateView,
):

    model = Request
    form_class = RequestForm
    template_name = "purchase_requests/request_form.html"
    context_object_name = "purchase_request"

    title_page = "Редактирование заявки"

    pk_url_kwarg = "request_id"

    login_url = reverse_lazy("homepage:login")
    success_url = reverse_lazy("purchase_requests:requests")

    def get_queryset(self):
        return Request.objects.created().filter(
            approvals__isnull=True,
            employee__user=self.request.user,
        )


@require_POST
@login_required(login_url="homepage:login")
def request_cancel(request, request_id):

    purchase_request = get_object_or_404(
        Request.objects.created().filter(
            approvals__isnull=True,
            employee__user=request.user,
        ),
        pk=request_id,
    )

    purchase_request.cancel()

    return redirect("purchase_requests:requests")


def request_detail_by_id(request, request_id):

    purchase_request = get_object_or_404(
        Request,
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
