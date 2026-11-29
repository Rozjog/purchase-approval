from django.shortcuts import render
from django.views.generic import DetailView
from employees.models import Employee
from purchase_approval.utils import DataMixin


def employees(request):
    employees_list = Employee.objects.order_by("name")

    context = {
        "employees": employees_list,
    }

    return render(
        request,
        "employees/employee_list.html",
        context,
    )


class EmployeeDetailView(DataMixin, DetailView):

    model = Employee
    template_name = "employees/employee_detail.html"
    context_object_name = "employee"

    pk_url_kwarg = "employee_id"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        return self.get_mixin_context(
            context,
            title=f"Сотрудник: {self.object.name}",
        )
