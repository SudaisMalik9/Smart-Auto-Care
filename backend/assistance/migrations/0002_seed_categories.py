from django.db import migrations


def create_categories(apps, schema_editor):
    AssistanceCategory = apps.get_model("assistance", "AssistanceCategory")

    categories = [
        ("Engine Problem", "Engine starting, noise or performance issues"),
        ("Battery Problem", "Battery failure or starting problems"),
        ("Tyre Problem", "Flat tyre, puncture or tyre damage"),
        ("Brake Problem", "Brake noise or braking issues"),
        ("Overheating", "Vehicle temperature or cooling issues"),
        ("Electrical Problem", "Lights, wiring or electrical faults"),
        ("Other", "Other vehicle problems"),
    ]

    for name, description in categories:
        AssistanceCategory.objects.get_or_create(
            name=name,
            defaults={"description": description},
        )


def remove_categories(apps, schema_editor):
    AssistanceCategory = apps.get_model("assistance", "AssistanceCategory")
    names = [
        "Engine Problem",
        "Battery Problem",
        "Tyre Problem",
        "Brake Problem",
        "Overheating",
        "Electrical Problem",
        "Other",
    ]
    AssistanceCategory.objects.filter(name__in=names).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("assistance", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_categories, remove_categories),
    ]