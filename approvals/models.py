from django.db import models


class Approval(models.Model):
    request = models.ForeignKey(
        "purchase_requests.Request",
        on_delete=models.PROTECT,
        related_name="approvals",
        verbose_name="Заявка",
    )

    employee = models.ForeignKey(
        "employees.Employee",
        on_delete=models.PROTECT,
        related_name="assigned_approvals",
        verbose_name="Ответственный сотрудник",
    )

    status = models.CharField(
        max_length=50,
        default="Ожидает решения",
        verbose_name="Статус согласования",
    )

    def can_approve(self):
        user = self.employee.user
        return bool(
            user and user.is_manager
            and self.request.employee_id != self.employee_id
            and self.request.status == self.request.Status.CREATED
        )

    def __str__(self):
        return f"Согласование №{self.pk}"

    class Meta:
        ordering = ["id"]
        verbose_name = "Согласование"
        verbose_name_plural = "Согласования"
