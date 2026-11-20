from django.db import migrations, models


def keep_only_last_four(apps, schema_editor):
    BankAccount = apps.get_model("dashboard", "BankAccount")
    for account in BankAccount.objects.exclude(account_number="").iterator():
        account.account_last4 = account.account_number[-4:]
        account.save(update_fields=["account_last4"])


class Migration(migrations.Migration):

    dependencies = [
        ("dashboard", "0008_tender_documents_bank_statements"),
    ]

    operations = [
        migrations.AddField(
            model_name="bankaccount",
            name="account_last4",
            field=models.CharField(blank=True, max_length=4),
        ),
        migrations.RunPython(keep_only_last_four, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name="bankaccount",
            name="account_number",
        ),
    ]
