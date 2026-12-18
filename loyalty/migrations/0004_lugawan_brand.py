from django.db import migrations, models


def rename_program(apps, schema_editor):
    Program = apps.get_model("loyalty", "Program")
    # Rename only the singleton branding row. Existing visits, rewards, claims
    # and all other fields are left untouched.
    Program.objects.using(schema_editor.connection.alias).update_or_create(
        pk=1, defaults={"name": "Lugawan sa Simbahan"}
    )


class Migration(migrations.Migration):
    dependencies = [("loyalty", "0003_alter_reward_visits_required")]
    operations = [
        migrations.AlterField(
            model_name="program",
            name="name",
            field=models.CharField(default="Lugawan sa Simbahan", max_length=80),
        ),
        migrations.RunPython(rename_program, migrations.RunPython.noop),
    ]
