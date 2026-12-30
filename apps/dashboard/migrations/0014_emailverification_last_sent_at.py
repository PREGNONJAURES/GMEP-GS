import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("dashboard", "0013_organization_type"),
    ]

    operations = [
        migrations.AddField(
            model_name="emailverification",
            name="last_sent_at",
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
    ]
