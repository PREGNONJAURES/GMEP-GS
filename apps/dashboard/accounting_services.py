from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import AccountingLine, AccountingTransaction, ActivityLog


@transaction.atomic
def post_accounting_transaction(entry, user, request):
    entry = AccountingTransaction.objects.select_for_update().get(pk=entry.pk)
    if entry.status != AccountingTransaction.Status.DRAFT:
        raise ValidationError("Seule une écriture en brouillon peut être comptabilisée.")
    if entry.journal.organization_id != entry.organization_id or not entry.journal.is_active:
        raise ValidationError("Le journal doit être actif et rattaché à la société.")

    totals = entry.lines.aggregate(debit=Sum("debit"), credit=Sum("credit"))
    debit = totals["debit"] or Decimal("0.00")
    credit = totals["credit"] or Decimal("0.00")
    if debit <= 0 or debit != credit:
        raise ValidationError(
            {"lines": "L’écriture doit être équilibrée et son total doit être supérieur à zéro."}
        )
    if entry.lines.count() < 2:
        raise ValidationError({"lines": "Une écriture doit contenir au moins deux lignes."})
    if (
        entry.lines.exclude(account__organization_id=entry.organization_id).exists()
        or entry.lines.filter(account__is_active=False).exists()
    ):
        raise ValidationError("Une ligne comptable référence un compte d’une autre société.")

    entry.status = AccountingTransaction.Status.POSTED
    entry.posted_by = user
    entry.posted_at = timezone.now()
    entry.save(update_fields=["status", "posted_by", "posted_at"])
    ActivityLog.objects.create(
        organization=entry.organization,
        actor=user,
        action="accounting_post",
        object_type="dashboard.AccountingTransaction",
        object_id=str(entry.pk),
        summary=f"Comptabilisation de l’écriture {entry.reference}",
        ip_address=request.META.get("REMOTE_ADDR"),
    )
    return entry


@transaction.atomic
def reverse_accounting_transaction(entry, user, request):
    entry = AccountingTransaction.objects.select_for_update().get(pk=entry.pk)
    if entry.status != AccountingTransaction.Status.POSTED:
        raise ValidationError("Seule une écriture comptabilisée peut être extournée.")
    if AccountingTransaction.objects.filter(reversal_of=entry).exists():
        raise ValidationError("Cette écriture a déjà été extournée.")
    if AccountingTransaction.objects.filter(
        organization=entry.organization, reference=f"REV-{entry.pk}"
    ).exists():
        raise ValidationError("La référence réservée à l’extourne est déjà utilisée.")
    reversal = AccountingTransaction.objects.create(
        organization=entry.organization,
        journal=entry.journal,
        reversal_of=entry,
        reference=f"REV-{entry.pk}",
        description=f"Extourne de {entry.reference}"[:255],
        entry_date=timezone.localdate(),
        status=AccountingTransaction.Status.POSTED,
        created_by=user,
        posted_by=user,
        posted_at=timezone.now(),
    )
    AccountingLine.objects.bulk_create(
        [
            AccountingLine(
                transaction=reversal,
                account=line.account,
                description=f"Extourne : {line.description}"[:255],
                debit=line.credit,
                credit=line.debit,
            )
            for line in entry.lines.select_related("account")
        ]
    )
    entry.status = AccountingTransaction.Status.REVERSED
    entry.save(update_fields=["status"])
    ActivityLog.objects.create(
        organization=entry.organization,
        actor=user,
        action="accounting_reverse",
        object_type="dashboard.AccountingTransaction",
        object_id=str(entry.pk),
        summary=f"Extourne de l’écriture {entry.reference}",
        changes={"reversal_reference": reversal.reference},
        ip_address=request.META.get("REMOTE_ADDR"),
    )
    return reversal
