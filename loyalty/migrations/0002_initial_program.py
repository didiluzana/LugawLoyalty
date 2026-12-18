from django.db import migrations

def seed(apps, schema_editor):
    Program = apps.get_model("loyalty", "Program")
    Reward = apps.get_model("loyalty", "Reward")
    Program.objects.get_or_create(pk=1, defaults={"name":"Tawi-Tawi Seafood"})
    for food, count in (("Iced tea", 3), ("Garlic rice", 5), ("Grilled fish", 10)):
        Reward.objects.get_or_create(food=food, visits_required=count)

class Migration(migrations.Migration):
    dependencies = [("loyalty", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
