from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class AccountManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields["role"] = "SUPER_ADMIN"
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "超级管理员"
        USER = "USER", "用户"

    role = models.CharField(max_length=16, choices=Role.choices, default=Role.USER)
    objects = AccountManager()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role__in=["SUPER_ADMIN", "USER"]),
                name="account_fixed_role",
            )
        ]


class Installation(models.Model):
    initialized = models.BooleanField(default=False)
