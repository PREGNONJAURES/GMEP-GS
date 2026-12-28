from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.password_validation import validate_password
from django.db.models import Q, Sum
from django.utils import timezone
from decimal import Decimal
import hashlib
import os
from rest_framework import serializers

from .models import (
    AccountingAccount,
    AccountingLine,
    AccountingTransaction,
    AccountingJournal,
    ActivityLog,
    BillOfMaterials,
    BillOfMaterialsLine,
    BankAccount,
    BankStatementLine,
    CalendarEvent,
    Client,
    CommandeVente,
    Equipment,
    Employe,
    InternalMessage,
    JurisdictionRuleSet,
    Notification,
    Organization,
    OrganizationDocument,
    OrganizationMembership,
    PayrollRun,
    Payslip,
    ProductionOrder,
    Produit,
    ProcurementTender,
    PurchaseOrder,
    PurchaseOrderLine,
    RecruitmentApplication,
    StockMovement,
    Supplier,
    TenderBid,
    Task,
    TaxDeclaration,
    MaintenanceWorkOrder,
    UserProfile,
)
from .country_codes import ISO_3166_1_ALPHA_2
from .legal_rules import calculate_payroll, calculate_tax, validate_payroll_rules, validate_tax_rules
from .module_access import default_modules_for

User = get_user_model()
SERVICE_DOMAIN_ROLES = {
    "accounting": OrganizationMembership.Role.ACCOUNTANT,
    "human_resources": OrganizationMembership.Role.HR,
    "sales": OrganizationMembership.Role.SALES,
    "operations": OrganizationMembership.Role.STOREKEEPER,
}


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = (
            "id", "name", "organization_type", "sector", "legal_name", "email", "phone", "address",
            "tax_id", "country_code", "tax_regime", "default_currency",
            "default_language", "created_at",
        )
        read_only_fields = ("id", "created_at")


class JurisdictionRuleSetSerializer(serializers.ModelSerializer):
    class Meta:
        model = JurisdictionRuleSet
        fields = (
            "id", "country_code", "tax_regime", "effective_from", "effective_to",
            "payroll_rules", "tax_rules", "source_label", "source_url", "verified",
            "verified_by", "verified_at", "created_by", "created_at",
        )
        read_only_fields = ("id", "verified", "verified_by", "verified_at", "created_by", "created_at")

    def validate_country_code(self, value):
        value = value.strip().upper()
        if len(value) != 2 or not value.isascii() or not value.isalpha():
            raise serializers.ValidationError("Utilisez le code pays ISO 3166-1 alpha-2.")
        return value

    def validate(self, attrs):
        start = attrs.get("effective_from", getattr(self.instance, "effective_from", None))
        end = attrs.get("effective_to", getattr(self.instance, "effective_to", None))
        if end and start and end < start:
            raise serializers.ValidationError(
                {"effective_to": "La fin de validité ne peut précéder le début."}
            )
        payroll_rules = attrs.get(
            "payroll_rules", getattr(self.instance, "payroll_rules", {})
        )
        tax_rules = attrs.get("tax_rules", getattr(self.instance, "tax_rules", {}))
        try:
            validate_payroll_rules(payroll_rules)
            validate_tax_rules(tax_rules)
        except serializers.ValidationError as error:
            raise serializers.ValidationError({"rules": error.detail}) from error
        source_label = attrs.get("source_label", getattr(self.instance, "source_label", ""))
        if not source_label.strip():
            raise serializers.ValidationError(
                {"source_label": "Citez le texte officiel ou la référence du barème."}
            )
        return attrs


class AccountingAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountingAccount
        fields = ("id", "code", "name", "account_type", "is_active")
        read_only_fields = ("id",)


class AccountingJournalSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountingJournal
        fields = ("id", "code", "name", "is_active")
        read_only_fields = ("id",)


class AccountingLineSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source="account.code", read_only=True)
    account_name = serializers.CharField(source="account.name", read_only=True)

    class Meta:
        model = AccountingLine
        fields = ("id", "account", "account_code", "account_name", "description", "debit", "credit")
        read_only_fields = ("id", "account_code", "account_name")

    def validate(self, attrs):
        debit = attrs.get("debit", Decimal("0"))
        credit = attrs.get("credit", Decimal("0"))
        if (debit > 0) == (credit > 0):
            raise serializers.ValidationError(
                "Chaque ligne doit avoir un débit ou un crédit, mais pas les deux."
            )
        return attrs


class AccountingTransactionSerializer(serializers.ModelSerializer):
    lines = AccountingLineSerializer(many=True)
    total_debit = serializers.SerializerMethodField()
    total_credit = serializers.SerializerMethodField()

    class Meta:
        model = AccountingTransaction
        fields = (
            "id", "journal", "reversal_of", "reference", "description", "entry_date", "status",
            "lines", "total_debit", "total_credit", "created_by", "posted_by",
            "posted_at", "created_at",
        )
        read_only_fields = (
            "id", "reversal_of", "status", "created_by", "posted_by", "posted_at", "created_at",
            "total_debit", "total_credit",
        )

    def validate_journal(self, journal):
        if journal.organization_id != self.context["request"].organization.id:
            raise serializers.ValidationError("Ce journal n’appartient pas à votre société.")
        if not journal.is_active:
            raise serializers.ValidationError("Ce journal est inactif.")
        return journal

    def validate_reference(self, reference):
        organization = self.context["request"].organization
        if AccountingTransaction.objects.filter(
            organization=organization, reference=reference
        ).exists():
            raise serializers.ValidationError("Cette référence existe déjà dans la société.")
        return reference

    def validate_lines(self, lines):
        if len(lines) < 2:
            raise serializers.ValidationError("Une écriture doit contenir au moins deux lignes.")
        organization_id = self.context["request"].organization.id
        account_ids = {line["account"].id for line in lines}
        valid_account_ids = set(
            AccountingAccount.objects.filter(
                organization_id=organization_id,
                is_active=True,
                id__in=account_ids,
            ).values_list("id", flat=True)
        )
        if account_ids != valid_account_ids:
            raise serializers.ValidationError(
                "Toutes les lignes doivent utiliser des comptes actifs de votre société."
            )
        return lines

    def get_total_debit(self, obj):
        total = obj.lines.aggregate(total=Sum("debit"))["total"] or Decimal("0")
        return format(total, "f")

    def get_total_credit(self, obj):
        total = obj.lines.aggregate(total=Sum("credit"))["total"] or Decimal("0")
        return format(total, "f")

    def create(self, validated_data):
        lines = validated_data.pop("lines")
        transaction_entry = AccountingTransaction.objects.create(**validated_data)
        AccountingLine.objects.bulk_create(
            [AccountingLine(transaction=transaction_entry, **line) for line in lines]
        )
        return transaction_entry


class PayrollPayslipInputSerializer(serializers.Serializer):
    employee = serializers.PrimaryKeyRelatedField(queryset=Employe.objects.all())
    bonuses = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal("0"), default=Decimal("0"))
    overtime_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal("0"), default=Decimal("0"))
    other_deductions = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal("0"), default=Decimal("0"))

    def validate_employee(self, employee):
        organization = self.context["request"].organization
        if employee.organization_id != organization.id or not employee.is_active:
            raise serializers.ValidationError("L’employé doit être actif et rattaché à votre société.")
        if employee.salaire_base < 0:
            raise serializers.ValidationError("Le salaire de base de l’employé est invalide.")
        return employee


class PayslipSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()

    class Meta:
        model = Payslip
        fields = (
            "id", "employee", "employee_name", "base_salary", "bonuses",
            "overtime_amount", "gross_pay", "income_tax", "social_contributions",
            "employer_contributions", "other_deductions", "net_pay", "currency",
            "calculation_details", "created_at",
        )
        read_only_fields = fields

    def get_employee_name(self, obj):
        return f"{obj.employee.prenom} {obj.employee.nom}"


class PayrollRunSerializer(serializers.ModelSerializer):
    payslips = PayrollPayslipInputSerializer(many=True, write_only=True)
    slips = PayslipSerializer(source="payslips", many=True, read_only=True)

    class Meta:
        model = PayrollRun
        fields = (
            "id", "period_start", "period_end", "status", "payslips", "slips",
            "rule_set", "rules_snapshot", "created_by", "approved_by",
            "approved_at", "paid_at", "created_at",
        )
        read_only_fields = (
            "id", "status", "slips", "rules_snapshot", "created_by", "approved_by", "approved_at",
            "paid_at", "created_at",
        )

    def validate(self, attrs):
        if attrs["period_end"] < attrs["period_start"]:
            raise serializers.ValidationError(
                {"period_end": "La fin de période doit être postérieure au début."}
            )
        employees = [slip["employee"].id for slip in attrs["payslips"]]
        if len(employees) != len(set(employees)):
            raise serializers.ValidationError(
                {"payslips": "Un employé ne peut apparaître qu’une fois par paie."}
            )
        if PayrollRun.objects.filter(
            organization=self.context["request"].organization,
            period_start=attrs["period_start"],
            period_end=attrs["period_end"],
        ).exists():
            raise serializers.ValidationError(
                "Une paie existe déjà pour cette période et cette société."
            )
        rule_set = JurisdictionRuleSet.objects.filter(
            organization=self.context["request"].organization,
            country_code=self.context["request"].organization.country_code,
            tax_regime=self.context["request"].organization.tax_regime,
            verified=True,
            effective_from__lte=attrs["period_start"],
        ).filter(
            Q(effective_to__isnull=True)
            | Q(effective_to__gte=attrs["period_end"])
        ).order_by("-effective_from").first()
        if rule_set is None:
            raise serializers.ValidationError(
                {"period_start": "Aucun barème social et fiscal vérifié ne couvre toute cette période."}
            )
        try:
            validate_payroll_rules(rule_set.payroll_rules)
        except serializers.ValidationError as error:
            raise serializers.ValidationError(
                {"rule_set": "Le barème de paie est incomplet ou invalide.", "details": error.detail}
            ) from error
        attrs["rule_set"] = rule_set
        return attrs

    def create(self, validated_data):
        payslips = validated_data.pop("payslips")
        rule_set = validated_data["rule_set"]
        payroll_run = PayrollRun.objects.create(**validated_data)
        payroll_run.rules_snapshot = {
            "country_code": rule_set.country_code,
            "tax_regime": rule_set.tax_regime,
            "effective_from": rule_set.effective_from.isoformat(),
            "effective_to": rule_set.effective_to.isoformat() if rule_set.effective_to else None,
            "payroll_rules": rule_set.payroll_rules,
            "source_label": rule_set.source_label,
            "source_url": rule_set.source_url,
        }
        payroll_run.save(update_fields=["rules_snapshot"])
        for values in payslips:
            employee = values["employee"]
            base_salary = employee.salaire_base
            gross_pay = base_salary + values["bonuses"] + values["overtime_amount"]
            calculation = calculate_payroll(gross_pay, rule_set.payroll_rules)
            income_tax = calculation["income_tax"]
            social_contributions = calculation["employee_contributions"]
            deductions = (
                income_tax
                + social_contributions
                + values["other_deductions"]
            )
            if deductions > gross_pay:
                raise serializers.ValidationError(
                    {"payslips": f"Les retenues dépassent le brut pour {employee.matricule}."}
                )
            Payslip.objects.create(
                payroll_run=payroll_run,
                employee=employee,
                base_salary=base_salary,
                gross_pay=gross_pay,
                income_tax=income_tax,
                social_contributions=social_contributions,
                employer_contributions=calculation["employer_contributions"],
                net_pay=gross_pay - deductions,
                currency=self.context["request"].organization.default_currency,
                calculation_details={
                    "income_tax": [
                        {key: str(value) for key, value in item.items()}
                        for item in calculation["income_tax_details"]
                    ],
                    "employee_contributions": [
                        {key: str(value) for key, value in item.items()}
                        for item in calculation["employee_contribution_details"]
                    ],
                    "employer_contributions": [
                        {key: str(value) for key, value in item.items()}
                        for item in calculation["employer_contribution_details"]
                    ],
                },
                **{key: value for key, value in values.items() if key != "employee"},
            )
        return payroll_run


class TaxDeclarationSerializer(serializers.ModelSerializer):
    taxable_base = serializers.DecimalField(
        max_digits=18, decimal_places=2, min_value=Decimal("0")
    )
    recoverable_tax = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=Decimal("0"),
        default=Decimal("0"),
    )

    class Meta:
        model = TaxDeclaration
        fields = (
            "id", "tax_type", "period_start", "period_end", "due_date",
            "taxable_base", "recoverable_tax", "amount_due", "rate_applied",
            "currency", "status", "reference", "rule_set", "rules_snapshot",
            "notes", "created_by", "filed_at", "paid_at", "created_at",
        )
        read_only_fields = (
            "id", "status", "rule_set", "rules_snapshot", "amount_due",
            "rate_applied", "currency", "created_by", "filed_at", "paid_at", "created_at",
        )

    def validate(self, attrs):
        period_start = attrs.get(
            "period_start", getattr(self.instance, "period_start", None)
        )
        period_end = attrs.get(
            "period_end", getattr(self.instance, "period_end", None)
        )
        if period_end < period_start:
            raise serializers.ValidationError(
                {"period_end": "La fin de période doit être postérieure au début."}
            )
        organization = self.context["request"].organization
        rule_set = JurisdictionRuleSet.objects.filter(
            organization=organization,
            country_code=organization.country_code,
            tax_regime=organization.tax_regime,
            verified=True,
            effective_from__lte=period_start,
        ).filter(
            Q(effective_to__isnull=True) | Q(effective_to__gte=period_end)
        ).order_by("-effective_from").first()
        if rule_set is None:
            raise serializers.ValidationError(
                {"period_start": "Aucun barème vérifié du pays de la société ne couvre cette période."}
            )
        try:
            validate_tax_rules(rule_set.tax_rules)
            tax_config = rule_set.tax_rules[
                attrs.get("tax_type", getattr(self.instance, "tax_type", None))
            ]
            calculation = calculate_tax(
                attrs.get("taxable_base", getattr(self.instance, "taxable_base", Decimal("0"))),
                attrs.get(
                    "recoverable_tax",
                    getattr(self.instance, "recoverable_tax", Decimal("0")),
                ),
                tax_config,
            )
        except KeyError as error:
            raise serializers.ValidationError(
                {"tax_type": "Cette taxe n’est pas définie dans le barème vérifié."}
            ) from error
        except serializers.ValidationError as error:
            raise serializers.ValidationError(
                {"tax_type": "Le barème fiscal est incomplet ou invalide.", "details": error.detail}
            ) from error
        attrs["rule_set"] = rule_set
        attrs["amount_due"] = calculation["amount_due"]
        attrs["rate_applied"] = calculation["rate"]
        attrs["currency"] = organization.default_currency
        attrs["rules_snapshot"] = {
            "country_code": rule_set.country_code,
            "tax_regime": rule_set.tax_regime,
            "effective_from": rule_set.effective_from.isoformat(),
            "effective_to": rule_set.effective_to.isoformat() if rule_set.effective_to else None,
            "tax_config": tax_config,
            "source_label": rule_set.source_label,
            "source_url": rule_set.source_url,
            "tax_before_credits": str(calculation["tax_before_credits"]),
        }
        return attrs


class MembershipSerializer(serializers.ModelSerializer):
    organization_id = serializers.IntegerField(read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    organization_type = serializers.CharField(source="organization.organization_type", read_only=True)
    sector = serializers.CharField(source="organization.sector", read_only=True)
    country_code = serializers.CharField(source="organization.country_code", read_only=True)
    tax_regime = serializers.CharField(source="organization.tax_regime", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)
    default_modules = serializers.SerializerMethodField()

    def get_default_modules(self, membership):
        return sorted(default_modules_for(membership))

    class Meta:
        model = OrganizationMembership
        fields = (
            "id", "organization_id", "organization_name", "organization_type", "sector", "country_code",
            "tax_regime", "email",
            "first_name", "last_name", "role", "is_active", "joined_at",
            "default_modules", "approved_modules",
        )
        read_only_fields = ("id", "joined_at")


class MemberInvitationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    role = serializers.ChoiceField(choices=OrganizationMembership.Role.choices)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    job_title = serializers.CharField(max_length=120, required=False, allow_blank=True)

    def validate_email(self, value):
        return BaseUserManager.normalize_email(value).strip().lower()

    def validate(self, attrs):
        for field in ("first_name", "last_name"):
            attrs[field] = attrs[field].strip()
            if not attrs[field]:
                raise serializers.ValidationError({field: "Ce champ est obligatoire."})
        attrs["organization_tax_regime"] = attrs["organization_tax_regime"].strip()
        if not attrs["organization_tax_regime"]:
            raise serializers.ValidationError(
                {"organization_tax_regime": "Indiquez le régime fiscal de la société."}
            )
        return attrs


class ClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = (
            "id", "code_client", "raison_sociale", "telephone", "email",
            "adresse", "notes", "is_active", "date_creation",
        )
        read_only_fields = ("id", "date_creation")


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Produit
        fields = (
            "id", "code", "designation", "barcode", "description", "prix_achat",
            "prix_vente", "stock_actuel", "stock_minimum", "is_active",
        )
        read_only_fields = ("id", "stock_actuel")


class SalesOrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommandeVente
        fields = (
            "id", "numero", "client", "montant", "currency", "status",
            "due_date", "date_creation",
        )
        read_only_fields = ("id", "date_creation")

    def validate_client(self, client):
        organization = self.context["request"].organization
        if client and client.organization_id != organization.id:
            raise serializers.ValidationError("Ce client n’appartient pas à votre société.")
        return client


class EmployeeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Employe
        fields = (
            "id", "matricule", "nom", "prenom", "fonction", "email",
            "telephone", "hire_date", "is_active",
        )
        read_only_fields = ("id",)


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = (
            "id", "code", "name", "email", "phone", "address", "tax_id",
            "notes", "is_active", "created_at",
        )
        read_only_fields = ("id", "created_at")


class BankAccountSerializer(serializers.ModelSerializer):
    account_number = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = BankAccount
        fields = (
            "id", "name", "bank_name", "account_number", "account_last4",
            "currency", "opening_balance", "accounting_account", "is_active",
        )
        read_only_fields = ("id", "account_last4")

    def validate_currency(self, value):
        return validate_currency_code(value)

    def validate_accounting_account(self, account):
        if account and account.organization_id != self.context["request"].organization.id:
            raise serializers.ValidationError("Le compte comptable doit appartenir à votre société.")
        return account

    def create(self, validated_data):
        account_number = validated_data.pop("account_number", "")
        validated_data["account_last4"] = account_number.strip()[-4:]
        return super().create(validated_data)

    def update(self, instance, validated_data):
        account_number = validated_data.pop("account_number", None)
        if account_number is not None:
            instance.account_last4 = account_number.strip()[-4:]
        return super().update(instance, validated_data)


class BankStatementLineSerializer(serializers.ModelSerializer):
    accounting_reference = serializers.CharField(
        source="accounting_transaction.reference", read_only=True
    )

    class Meta:
        model = BankStatementLine
        fields = (
            "id", "account", "transaction_date", "reference", "description",
            "debit", "credit", "accounting_transaction", "accounting_reference",
            "imported_at",
        )
        read_only_fields = (
            "id", "accounting_transaction", "accounting_reference", "imported_at",
        )


class TenderBidSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    currency = serializers.CharField(read_only=True)

    class Meta:
        model = TenderBid
        fields = (
            "id", "tender", "supplier", "supplier_name", "amount", "currency",
            "proposal", "submitted_at",
        )
        read_only_fields = ("id", "supplier_name", "submitted_at")

    def validate(self, attrs):
        tender = attrs.get("tender", getattr(self.instance, "tender", None))
        supplier = attrs.get("supplier", getattr(self.instance, "supplier", None))
        request = self.context["request"]
        if tender.organization_id != request.organization.id:
            raise serializers.ValidationError({"tender": "Cet appel d’offres n’appartient pas à votre société."})
        if tender.status != ProcurementTender.Status.OPEN or tender.closes_at <= timezone.now():
            raise serializers.ValidationError({"tender": "Cet appel d’offres n’accepte plus de propositions."})
        if supplier.organization_id != request.organization.id or not supplier.is_active:
            raise serializers.ValidationError({"supplier": "Le fournisseur doit être actif dans votre société."})
        return attrs


class ProcurementTenderSerializer(serializers.ModelSerializer):
    bids = TenderBidSerializer(many=True, read_only=True)
    awarded_bid = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = ProcurementTender
        fields = (
            "id", "reference", "title", "description", "published_at", "closes_at",
            "status", "bids", "awarded_bid", "created_at",
        )
        read_only_fields = ("id", "published_at", "status", "bids", "awarded_bid", "created_at")

    def validate_reference(self, value):
        queryset = ProcurementTender.objects.filter(
            organization=self.context["request"].organization, reference=value
        )
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("Cette référence existe déjà dans la société.")
        return value

    def validate(self, attrs):
        closes_at = attrs.get("closes_at", getattr(self.instance, "closes_at", None))
        if closes_at and closes_at <= timezone.now():
            raise serializers.ValidationError({"closes_at": "La clôture doit être située dans le futur."})
        if self.instance and self.instance.status != ProcurementTender.Status.DRAFT:
            raise serializers.ValidationError("Seul un appel d’offres en brouillon peut être modifié.")
        return attrs


class OrganizationDocumentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True)
    download_url = serializers.SerializerMethodField()
    MAX_FILE_SIZE = 10 * 1024 * 1024
    ALLOWED_TYPES = {
        ".pdf": ("application/pdf", b"%PDF-"),
        ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
        ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
        ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
        ".csv": ("text/csv", None),
        ".xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", b"PK\x03\x04"),
    }

    class Meta:
        model = OrganizationDocument
        fields = (
            "id", "title", "category", "file", "original_filename", "content_type",
            "file_size", "sha256", "uploaded_by", "uploaded_at", "download_url",
        )
        read_only_fields = (
            "id", "original_filename", "content_type", "file_size", "sha256",
            "uploaded_by", "uploaded_at", "download_url",
        )

    def get_download_url(self, obj):
        return f"/api/documents/{obj.pk}/download/"

    def validate_file(self, uploaded_file):
        if uploaded_file.size > self.MAX_FILE_SIZE:
            raise serializers.ValidationError("La taille maximale autorisée est de 10 Mo.")
        extension = os.path.splitext(uploaded_file.name.lower())[1]
        allowed = self.ALLOWED_TYPES.get(extension)
        if allowed is None:
            raise serializers.ValidationError("Format non autorisé (PDF, PNG, JPG, CSV ou XLSX).")
        signature = uploaded_file.read(8)
        uploaded_file.seek(0)
        mime_type, expected_signature = allowed
        if expected_signature and not signature.startswith(expected_signature):
            raise serializers.ValidationError("Le contenu du fichier ne correspond pas à son extension.")
        if extension == ".csv" and b"\x00" in signature:
            raise serializers.ValidationError("Le fichier CSV contient des données binaires invalides.")
        uploaded_file.gmep_content_type = mime_type
        return uploaded_file

    def create(self, validated_data):
        uploaded_file = validated_data["file"]
        digest = hashlib.sha256()
        for chunk in uploaded_file.chunks():
            digest.update(chunk)
        uploaded_file.seek(0)
        original_filename = os.path.basename(uploaded_file.name.replace("\\", "/"))[:255]
        return OrganizationDocument.objects.create(
            **validated_data,
            original_filename=original_filename,
            content_type=uploaded_file.gmep_content_type,
            file_size=uploaded_file.size,
            sha256=digest.hexdigest(),
        )


class StockMovementSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockMovement
        fields = (
            "id", "product", "movement_type", "quantity", "reference",
            "note", "created_by", "created_at",
        )
        read_only_fields = ("id", "created_by", "created_at")

    def validate_product(self, product):
        if product.organization_id != self.context["request"].organization.id:
            raise serializers.ValidationError("Ce produit n’appartient pas à votre société.")
        return product


class PurchaseOrderLineSerializer(serializers.ModelSerializer):
    product_code = serializers.CharField(source="product.code", read_only=True)
    product_name = serializers.CharField(source="product.designation", read_only=True)
    quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3, min_value=Decimal("0.001")
    )
    unit_cost = serializers.DecimalField(
        max_digits=18, decimal_places=2, min_value=Decimal("0")
    )

    class Meta:
        model = PurchaseOrderLine
        fields = ("id", "product", "product_code", "product_name", "quantity", "unit_cost")
        read_only_fields = ("id", "product_code", "product_name")

    def validate_product(self, product):
        if product.organization_id != self.context["request"].organization.id or not product.is_active:
            raise serializers.ValidationError("Le produit doit être actif et rattaché à votre société.")
        return product


class PurchaseOrderSerializer(serializers.ModelSerializer):
    lines = PurchaseOrderLineSerializer(many=True)
    total_amount = serializers.SerializerMethodField()

    class Meta:
        model = PurchaseOrder
        fields = (
            "id", "supplier", "reference", "status", "expected_at", "lines",
            "total_amount", "created_by", "approved_by", "created_at", "received_at",
        )
        read_only_fields = (
            "id", "status", "total_amount", "created_by", "approved_by",
            "created_at", "received_at",
        )

    def validate_supplier(self, supplier):
        if supplier.organization_id != self.context["request"].organization.id or not supplier.is_active:
            raise serializers.ValidationError("Le fournisseur doit être actif et rattaché à votre société.")
        return supplier

    def validate_reference(self, reference):
        if PurchaseOrder.objects.filter(
            organization=self.context["request"].organization, reference=reference
        ).exists():
            raise serializers.ValidationError("Cette référence existe déjà dans la société.")
        return reference

    def validate_lines(self, lines):
        if not lines:
            raise serializers.ValidationError("Le bon de commande doit contenir au moins une ligne.")
        product_ids = [line["product"].pk for line in lines]
        if len(product_ids) != len(set(product_ids)):
            raise serializers.ValidationError("Un produit ne peut apparaître qu’une fois par commande.")
        return lines

    def get_total_amount(self, obj):
        from django.db.models import F, Sum

        total = obj.lines.aggregate(total=Sum(F("quantity") * F("unit_cost")))["total"] or Decimal("0")
        return format(total, "f")

    def create(self, validated_data):
        lines = validated_data.pop("lines")
        order = PurchaseOrder.objects.create(**validated_data)
        PurchaseOrderLine.objects.bulk_create(
            [PurchaseOrderLine(purchase_order=order, **line) for line in lines]
        )
        return order

    def update(self, instance, validated_data):
        lines = validated_data.pop("lines", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if lines is not None:
            instance.lines.all().delete()
            PurchaseOrderLine.objects.bulk_create(
                [PurchaseOrderLine(purchase_order=instance, **line) for line in lines]
            )
        return instance


class EquipmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Equipment
        fields = ("id", "code", "name", "location", "status", "acquired_at", "created_at")
        read_only_fields = ("id", "status", "created_at")


class MaintenanceWorkOrderSerializer(serializers.ModelSerializer):
    equipment_code = serializers.CharField(source="equipment.code", read_only=True)
    cost = serializers.DecimalField(
        max_digits=18, decimal_places=2, min_value=Decimal("0"),
        default=Decimal("0"),
    )

    class Meta:
        model = MaintenanceWorkOrder
        fields = (
            "id", "equipment", "equipment_code", "work_type", "title", "description",
            "scheduled_at", "status", "cost", "created_by", "completed_at", "created_at",
        )
        read_only_fields = ("id", "equipment_code", "status", "created_by", "completed_at", "created_at")

    def validate_equipment(self, equipment):
        if equipment.organization_id != self.context["request"].organization.id:
            raise serializers.ValidationError("Cet équipement n’appartient pas à votre société.")
        if equipment.status == Equipment.Status.RETIRED:
            raise serializers.ValidationError("Un équipement retiré ne peut pas être maintenu.")
        return equipment


class BillOfMaterialsLineSerializer(serializers.ModelSerializer):
    component_code = serializers.CharField(source="component.code", read_only=True)
    component_name = serializers.CharField(source="component.designation", read_only=True)
    quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3, min_value=Decimal("0.001")
    )

    class Meta:
        model = BillOfMaterialsLine
        fields = ("id", "component", "component_code", "component_name", "quantity")
        read_only_fields = ("id", "component_code", "component_name")

    def validate_component(self, component):
        organization = self.context["request"].organization
        if component.organization_id != organization.id or not component.is_active:
            raise serializers.ValidationError(
                "La matière première doit être active et appartenir à votre société."
            )
        return component


class BillOfMaterialsSerializer(serializers.ModelSerializer):
    product_code = serializers.CharField(source="product.code", read_only=True)
    product_name = serializers.CharField(source="product.designation", read_only=True)
    lines = BillOfMaterialsLineSerializer(many=True)

    class Meta:
        model = BillOfMaterials
        fields = (
            "id", "code", "name", "product", "product_code", "product_name",
            "is_active", "lines", "created_at",
        )
        read_only_fields = ("id", "product_code", "product_name", "created_at")

    def validate_product(self, product):
        if product.organization_id != self.context["request"].organization.id:
            raise serializers.ValidationError(
                "Le produit fini doit appartenir à votre société."
            )
        return product

    def validate_lines(self, lines):
        if not lines:
            raise serializers.ValidationError("La nomenclature doit contenir au moins une matière.")
        product = self.initial_data.get("product")
        if self.instance:
            product = self.initial_data.get("product", self.instance.product_id)
        try:
            product_id = int(product)
        except (TypeError, ValueError):
            product_id = None
        component_ids = [line["component"].pk for line in lines]
        if len(component_ids) != len(set(component_ids)):
            raise serializers.ValidationError("Une matière ne peut apparaître qu’une fois.")
        if product_id in component_ids:
            raise serializers.ValidationError(
                "Le produit fini ne peut pas être sa propre matière première."
            )
        return lines

    def validate(self, attrs):
        if self.instance and self.instance.production_orders.exists():
            raise serializers.ValidationError(
                "Une nomenclature utilisée en production est immuable. Créez une nouvelle version."
            )
        return attrs

    def create(self, validated_data):
        lines = validated_data.pop("lines")
        bill = BillOfMaterials.objects.create(**validated_data)
        BillOfMaterialsLine.objects.bulk_create(
            [BillOfMaterialsLine(bill_of_materials=bill, **line) for line in lines]
        )
        return bill

    def update(self, instance, validated_data):
        lines = validated_data.pop("lines", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if lines is not None:
            instance.lines.all().delete()
            BillOfMaterialsLine.objects.bulk_create(
                [BillOfMaterialsLine(bill_of_materials=instance, **line) for line in lines]
            )
        return instance


class ProductionOrderSerializer(serializers.ModelSerializer):
    bill_of_materials_code = serializers.CharField(
        source="bill_of_materials.code", read_only=True
    )
    product_name = serializers.CharField(
        source="bill_of_materials.product.designation", read_only=True
    )

    class Meta:
        model = ProductionOrder
        fields = (
            "id", "bill_of_materials", "bill_of_materials_code", "product_name",
            "reference", "quantity", "status", "component_snapshot", "started_at",
            "completed_at", "created_at",
        )
        read_only_fields = (
            "id", "bill_of_materials_code", "product_name", "status",
            "component_snapshot", "started_at", "completed_at", "created_at",
        )

    def validate_bill_of_materials(self, bill):
        if bill.organization_id != self.context["request"].organization.id or not bill.is_active:
            raise serializers.ValidationError(
                "La nomenclature doit être active et appartenir à votre société."
            )
        if not bill.lines.exists():
            raise serializers.ValidationError("Cette nomenclature ne contient aucune matière.")
        return bill

    def validate_reference(self, reference):
        queryset = ProductionOrder.objects.filter(
            organization=self.context["request"].organization, reference=reference
        )
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("Cette référence existe déjà dans la société.")
        return reference

    def validate(self, attrs):
        if self.instance and self.instance.status != ProductionOrder.Status.PLANNED:
            raise serializers.ValidationError(
                "Seul un ordre planifié peut être modifié."
            )
        return attrs

    def create(self, validated_data):
        bill = validated_data["bill_of_materials"]
        validated_data["component_snapshot"] = [
            {
                "product_id": line.component_id,
                "code": line.component.code,
                "name": line.component.designation,
                "quantity_per_unit": str(line.quantity),
            }
            for line in bill.lines.select_related("component").order_by("component_id")
        ]
        return ProductionOrder.objects.create(**validated_data)


class RecruitmentApplicationSerializer(serializers.ModelSerializer):
    employee_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = RecruitmentApplication
        fields = (
            "id", "position", "first_name", "last_name", "email", "phone",
            "status", "notes", "employee_id", "created_at",
        )
        read_only_fields = ("id", "status", "employee_id", "created_at")

    def validate(self, attrs):
        if self.instance and self.instance.status in (
            RecruitmentApplication.Status.HIRED,
            RecruitmentApplication.Status.REJECTED,
        ):
            raise serializers.ValidationError("Une candidature clôturée ne peut plus être modifiée.")
        for field in ("position", "first_name", "last_name"):
            value = attrs.get(field, getattr(self.instance, field, "")).strip()
            if not value:
                raise serializers.ValidationError({field: "Ce champ est obligatoire."})
            attrs[field] = value
        return attrs


class TaskSerializer(serializers.ModelSerializer):
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = Task
        fields = (
            "id", "title", "description", "assigned_to", "due_at", "status",
            "created_by", "created_at", "is_overdue",
        )
        read_only_fields = ("id", "created_by", "created_at", "is_overdue")

    def validate_assigned_to(self, user):
        if user and not OrganizationMembership.objects.filter(
            organization=self.context["request"].organization,
            user=user,
            is_active=True,
        ).exists():
            raise serializers.ValidationError("Cet utilisateur n’appartient pas à votre société.")
        return user


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ("id", "title", "message", "read_at", "created_at")
        read_only_fields = fields


class ActivityLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True)

    class Meta:
        model = ActivityLog
        fields = (
            "id", "actor_email", "action", "object_type", "object_id",
            "summary", "changes", "ip_address", "created_at",
        )
        read_only_fields = fields


class InternalMessageSerializer(serializers.ModelSerializer):
    sender_email = serializers.EmailField(source="sender.email", read_only=True)

    class Meta:
        model = InternalMessage
        fields = (
            "id", "sender_email", "recipient", "subject", "body", "read_at",
            "created_at",
        )
        read_only_fields = ("id", "sender_email", "read_at", "created_at")

    def validate_recipient(self, recipient):
        if not OrganizationMembership.objects.filter(
            organization=self.context["request"].organization,
            user=recipient,
            is_active=True,
        ).exists():
            raise serializers.ValidationError("Le destinataire n’appartient pas à votre société.")
        return recipient


class CalendarEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = CalendarEvent
        fields = ("id", "title", "description", "starts_at", "ends_at", "created_by", "created_at")
        read_only_fields = ("id", "created_by", "created_at")

    def validate(self, attrs):
        starts_at = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends_at = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if starts_at and ends_at and ends_at <= starts_at:
            raise serializers.ValidationError({"ends_at": "La fin doit être après le début."})
        return attrs


class RegistrationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, min_length=12, max_length=256
    )
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    job_title = serializers.CharField(max_length=120, required=False, allow_blank=True)
    organization_name = serializers.CharField(max_length=180)
    organization_legal_name = serializers.CharField(
        max_length=220, required=False, allow_blank=True
    )
    organization_email = serializers.EmailField(required=False, allow_blank=True)
    organization_phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    organization_address = serializers.CharField(required=False, allow_blank=True)
    organization_tax_id = serializers.CharField(max_length=80, required=False, allow_blank=True)
    organization_country_code = serializers.CharField(min_length=2, max_length=2)
    organization_tax_regime = serializers.CharField(max_length=80)
    default_currency = serializers.RegexField(r"^[A-Z]{3}$", default="XOF")
    preferred_language = serializers.ChoiceField(choices=("fr", "en"), default="fr")

    def validate_email(self, value):
        value = BaseUserManager.normalize_email(value).strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Un compte utilise déjà cette adresse e-mail.")
        return value

    def validate_organization_country_code(self, value):
        country_code = value.strip().upper()
        if country_code not in ISO_3166_1_ALPHA_2:
            raise serializers.ValidationError(
                "Sélectionnez un code pays ISO 3166-1 alpha-2 valide."
            )
        return country_code

    def validate_password(self, value):
        candidate = User(
            first_name=self.initial_data.get("first_name", ""),
            last_name=self.initial_data.get("last_name", ""),
        )
        try:
            validate_password(value, user=candidate)
        except DjangoValidationError as error:
            raise serializers.ValidationError(list(error.messages)) from error
        return value

    def validate(self, attrs):
        for field in ("first_name", "last_name", "organization_name"):
            attrs[field] = attrs[field].strip()
            if not attrs[field]:
                raise serializers.ValidationError({field: "Ce champ est obligatoire."})
        attrs["organization_tax_regime"] = attrs["organization_tax_regime"].strip()
        if not attrs["organization_tax_regime"]:
            raise serializers.ValidationError(
                {"organization_tax_regime": "Indiquez le régime fiscal de la société."}
            )
        return attrs


class SmallBusinessRegistrationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, min_length=12, max_length=256
    )
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    address = serializers.CharField(max_length=500)
    phone = serializers.CharField(max_length=40)
    organization_name = serializers.CharField(max_length=180)
    sector = serializers.ChoiceField(
        choices=tuple(
            (value, label)
            for value, label in Organization.Sector.choices
            if value
        )
    )

    def validate_email(self, value):
        value = BaseUserManager.normalize_email(value).strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Un compte utilise déjà cette adresse e-mail.")
        return value

    def validate_password(self, value):
        candidate = User(
            first_name=self.initial_data.get("first_name", ""),
            last_name=self.initial_data.get("last_name", ""),
        )
        try:
            validate_password(value, user=candidate)
        except DjangoValidationError as error:
            raise serializers.ValidationError(list(error.messages)) from error
        return value

    def validate(self, attrs):
        for field in ("first_name", "last_name", "address", "phone", "organization_name"):
            attrs[field] = attrs[field].strip()
            if not attrs[field]:
                raise serializers.ValidationError({field: "Ce champ est obligatoire."})
        return attrs


class EmployeeRegistrationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, min_length=12, max_length=256
    )
    password_confirm = serializers.CharField(
        write_only=True, trim_whitespace=False, min_length=12, max_length=256
    )
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    address = serializers.CharField(max_length=500)
    phone = serializers.CharField(max_length=40)
    job_title = serializers.CharField(max_length=120)
    service_domain = serializers.ChoiceField(choices=tuple(SERVICE_DOMAIN_ROLES))
    organization_name = serializers.CharField(max_length=180)
    company_code = serializers.CharField(max_length=64, trim_whitespace=True)
    preferred_language = serializers.ChoiceField(
        choices=("fr", "en"), default="fr"
    )

    def validate_email(self, value):
        value = BaseUserManager.normalize_email(value).strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Un compte utilise déjà cette adresse e-mail.")
        return value

    def validate_password(self, value):
        candidate = User(
            first_name=self.initial_data.get("first_name", ""),
            last_name=self.initial_data.get("last_name", ""),
        )
        try:
            validate_password(value, user=candidate)
        except DjangoValidationError as error:
            raise serializers.ValidationError(list(error.messages)) from error
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Les mots de passe ne correspondent pas."}
            )
        for field in (
            "first_name", "last_name", "address", "phone", "job_title",
            "organization_name", "company_code",
        ):
            attrs[field] = attrs[field].strip()
            if not attrs[field]:
                raise serializers.ValidationError({field: "Ce champ est obligatoire."})
        return attrs


class ProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)
    memberships = MembershipSerializer(source="user.memberships", many=True, read_only=True)

    class Meta:
        model = UserProfile
        fields = (
            "email", "first_name", "last_name", "phone", "address", "job_title",
            "service_domain", "preferred_language", "memberships",
        )


def validate_currency_code(value):
    value = value.upper()
    if len(value) != 3 or not value.isalpha():
        raise serializers.ValidationError("Utilisez un code devise ISO à trois lettres.")
    return value
