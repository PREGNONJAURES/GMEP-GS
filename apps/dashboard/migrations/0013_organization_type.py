from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("dashboard", "0012_module_access_and_mfa_policy"),
    ]

    operations = [
        migrations.AddField(
            model_name="organization",
            name="organization_type",
            field=models.CharField(
                choices=[("full", "Grande entreprise"), ("small", "Petite entreprise")],
                default="full",
                max_length=10,
            ),
        ),
        migrations.RunPython(
            lambda apps, schema_editor: apps.get_model("dashboard", "Organization").objects.exclude(
                sector=""
            ).update(organization_type="small"),
            migrations.RunPython.noop,
        ),
    ]
