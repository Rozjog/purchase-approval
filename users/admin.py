from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from employees.models import Employee

from .models import User


class EmployeeInline(admin.TabularInline):
    """Заявки связаны с пользователем через сотрудника."""

    model = Employee
    fields = readonly_fields = ("name", "requests_list")
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_view_or_change_permission(self, request, obj=None):
        return super().has_view_or_change_permission(
            request, obj
        ) and request.user.has_perm("purchase_requests.view_request")

    @admin.display(description="Заявки")
    def requests_list(self, obj):
        return (
            ", ".join(
                f"№{item.pk} {item.name} ({item.status})"
                for item in obj.requests.all()
            )
            or "—"
        )


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    inlines = (EmployeeInline,)
    ordering = ("display_name", "username")
    list_per_page = 20
    list_display_links = ("id", "username")
    list_display = (
        "id",
        "username",
        "display_name",
        "email",
        "is_staff",
        "is_active",
    )

    search_fields = (
        "username",
        "display_name",
        "email",
    )

    fieldsets = UserAdmin.fieldsets + (
        (
            "Дополнительная информация",
            {"fields": ("display_name",)},
        ),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Дополнительная информация",
            {"fields": ("display_name", "email")},
        ),
    )
