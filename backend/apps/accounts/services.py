from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework.exceptions import PermissionDenied

from .models import Installation, User


@transaction.atomic
def initialize_accounts(admin_username, admin_password, user_username, user_password):
    installation = Installation.objects.select_for_update().get(pk=1)
    if installation.initialized or User.objects.exists():
        raise PermissionDenied("系统已完成首次设置。")
    accounts = [
        User(username=admin_username, role=User.Role.SUPER_ADMIN),
        User(username=user_username, role=User.Role.USER),
    ]
    if admin_username == user_username:
        raise ValidationError("两个账号的用户名需要不同。")
    for account, password in zip(accounts, [admin_password, user_password]):
        account.full_clean(exclude=["password"])
        validate_password(password, account)
        account.set_password(password)
        account.save()
    installation.initialized = True
    installation.save(update_fields=["initialized"])
    return accounts[0]
