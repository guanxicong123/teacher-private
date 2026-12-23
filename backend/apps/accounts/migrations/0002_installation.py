from django.db import migrations


def create_installation(apps, schema_editor):
    apps.get_model("accounts", "Installation").objects.using(
        schema_editor.connection.alias
    ).get_or_create(pk=1)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]
    operations = [migrations.RunPython(create_installation, migrations.RunPython.noop)]
