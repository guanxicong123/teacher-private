from django.contrib.auth.hashers import make_password
from django.db import migrations


def create_default_accounts(apps, schema_editor):
    alias = schema_editor.connection.alias
    user_model = apps.get_model("accounts", "User")
    if user_model.objects.using(alias).exists():
        return
    user_model.objects.using(alias).bulk_create(
        [
            user_model(
                username="admin",
                role="SUPER_ADMIN",
                password=make_password("admin123456"),
            ),
            user_model(
                username="user", role="USER", password=make_password("user123456")
            ),
        ]
    )
    apps.get_model("accounts", "Installation").objects.using(alias).filter(pk=1).update(
        initialized=True
    )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_installation")]
    operations = [
        migrations.RunPython(create_default_accounts, migrations.RunPython.noop)
    ]
