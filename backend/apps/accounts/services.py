from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework.exceptions import ValidationError as ApiValidationError

from .models import User


@transaction.atomic
def change_password(user_id, old_password, new_password):
    account = User.objects.select_for_update().get(pk=user_id)
    if not account.check_password(old_password):
        raise ApiValidationError({"old_password": ["原密码不正确。"]})
    try:
        validate_password(new_password, account)
    except ValidationError as exc:
        raise ApiValidationError({"new_password": exc.messages}) from exc
    account.set_password(new_password)
    account.save(update_fields=["password"])
    return account
