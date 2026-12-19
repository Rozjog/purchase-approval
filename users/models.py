from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.functional import cached_property


class User(AbstractUser):
    display_name = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Имя для отображения",
    )

    @cached_property
    def is_manager(self):
        return self.is_active and self.groups.filter(
            name="Менеджеры закупок"
        ).exists()

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"

    def __str__(self):
        return self.username
