from django.conf import settings
from django.db import models


class Employee(models.Model):
    name = models.CharField(
        max_length=200,
        verbose_name="Имя сотрудника",
    )

    role = models.CharField(
        max_length=120,
        verbose_name="Должность",
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="employee_profile",
        null=True,
        blank=True,
        verbose_name="Учётная запись",
    )

    def __str__(self):
        return self.name

    class Meta:
        ordering = ["name"]
        verbose_name = "Сотрудник"
        verbose_name_plural = "Сотрудники"
