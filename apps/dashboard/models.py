from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
import uuid


class Organization(models.Model):
    class OrganizationType(models.TextChoices):
        FULL = "full", "Grande entreprise"
        SMALL = "small", "Petite entreprise"

    class Sector(models.TextChoices):
        COMMERCE = "commerce", "Commerce"
        ACCOUNTING = "accounting", "Comptabilité"
        FINANCE = "finance", "Finance"
        SERVICES = "services", "Services"
        CONSULTING = "consulting", "Conseil"
        IT = "it", "Informatique"
        TELECOMMUNICATIONS = "telecommunications", "Télécommunications"
        LOGISTICS = "logistics", "Logistique"
        TRANSPORT = "transport", "Transport"
        AGRICULTURE = "agriculture", "Agriculture"
        AGRIFOOD = "agrifood", "Agroalimentaire"
        LIVESTOCK = "livestock", "Élevage"
        CONSTRUCTION = "construction", "BTP"
        LIGHT_INDUSTRY = "light_industry", "Industrie légère"
        ELECTRICITY = "electricity", "Électricité"
        SOLAR_ENERGY = "solar_energy", "Énergie solaire"
        REAL_ESTATE = "real_estate", "Immobilier"
        HEALTH = "health", "Santé"
        EDUCATION = "education", "Éducation"
        CRAFTS = "crafts", "Artisanat"
        EVENTS = "events", "Événementiel"
        BEAUTY = "beauty", "Beauté"
        OTHER = "other", "Autre"

    name = models.CharField(max_length=180)
    organization_type = models.CharField(
        max_length=10,
        choices=OrganizationType.choices,
        default=OrganizationType.FULL,
    )
    sector = models.CharField(
        max_length=32, choices=Sector.choices, blank=True, default=""
    )
    legal_name = models.CharField(max_length=220, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    tax_id = models.CharField(max_length=80, blank=True)
    country_code = models.CharField(max_length=2, blank=True)
    tax_regime = models.CharField(max_length=80, blank=True)
    default_currency = models.CharField(max_length=3, default="XOF")
    default_language = models.CharField(max_length=10, default="fr")
    enrollment_code_hash = models.CharField(max_length=128, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class OrganizationMembership(models.Model):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrateur"
        ACCOUNTANT = "accountant", "Comptable"
        HR = "hr", "Ressources humaines"
        DIRECTOR = "director", "Directeur"
        STOREKEEPER = "storekeeper", "Magasinier"
        SALES = "sales", "Commercial"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="memberships"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.SALES)
    is_active = models.BooleanField(default=True)
    approved_modules = models.JSONField(default=list, blank=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "user"], name="unique_organization_member"
            )
        ]
        ordering = ["user__last_name", "user__first_name"]

    def __str__(self):
        return f"{self.user} — {self.organization} ({self.role})"


class ModuleAccessRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        APPROVED = "approved", "Approuvée"
        REJECTED = "rejected", "Refusée"

    membership = models.ForeignKey(
        OrganizationMembership, on_delete=models.CASCADE, related_name="module_requests"
    )
    module = models.CharField(max_length=32)
    reason = models.CharField(max_length=500)
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PENDING
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="decided_module_requests",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["membership", "module"],
                condition=models.Q(status="pending"),
                name="unique_pending_module_request",
            )
        ]

    def __str__(self):
        return f"{self.membership} — {self.module} ({self.status})"


class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    job_title = models.CharField(max_length=120, blank=True)
    service_domain = models.CharField(max_length=40, blank=True)
    preferred_language = models.CharField(max_length=10, default="fr")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Profil de {self.user}"


class Client(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="clients",
        null=True, blank=True,
    )
    code_client = models.CharField(max_length=50)
    raison_sociale = models.CharField(max_length=255)
    telephone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    adresse = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["raison_sociale"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code_client"],
                name="unique_client_code_per_org",
            )
        ]

    def __str__(self):
        return self.raison_sociale


class Produit(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="products",
        null=True, blank=True,
    )
    code = models.CharField(max_length=50)
    designation = models.CharField(max_length=255)
    barcode = models.CharField(max_length=80, blank=True)
    description = models.TextField(blank=True)
    prix_achat = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    prix_vente = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    stock_actuel = models.DecimalField(
        max_digits=14, decimal_places=3, default=0, validators=[MinValueValidator(0)]
    )
    stock_minimum = models.DecimalField(
        max_digits=14, decimal_places=3, default=0, validators=[MinValueValidator(0)]
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["designation"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"], name="unique_product_code_per_org"
            )
        ]

    def __str__(self):
        return self.designation


class CommandeVente(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="sales_orders",
        null=True, blank=True,
    )
    numero = models.CharField(max_length=50)
    client = models.ForeignKey(
        Client, on_delete=models.PROTECT, related_name="sales_orders",
        null=True, blank=True,
    )
    montant = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    currency = models.CharField(max_length=3, default="XOF")
    status = models.CharField(
        max_length=20,
        choices=[
            ("draft", "Brouillon"),
            ("confirmed", "Confirmée"),
            ("invoiced", "Facturée"),
            ("paid", "Payée"),
            ("cancelled", "Annulée"),
        ],
        default="draft",
    )
    due_date = models.DateField(null=True, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_creation"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "numero"],
                name="unique_sales_order_number_per_org",
            )
        ]

    def __str__(self):
        return self.numero


class Employe(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="employees",
        null=True, blank=True,
    )
    matricule = models.CharField(max_length=50)
    nom = models.CharField(max_length=150)
    prenom = models.CharField(max_length=150)
    fonction = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    telephone = models.CharField(max_length=40, blank=True)
    hire_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    # Salary data is intentionally kept out of the employee API serializer.
    salaire_base = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )

    class Meta:
        ordering = ["nom", "prenom"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "matricule"],
                name="unique_employee_number_per_org",
            )
        ]

    def __str__(self):
        return f"{self.nom} {self.prenom}"


class Supplier(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="suppliers"
    )
    code = models.CharField(max_length=50)
    name = models.CharField(max_length=220)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    tax_id = models.CharField(max_length=80, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"], name="unique_supplier_code_per_org"
            )
        ]

    def __str__(self):
        return self.name


class StockMovement(models.Model):
    class MovementType(models.TextChoices):
        IN = "in", "Entrée"
        OUT = "out", "Sortie"
        ADJUSTMENT = "adjustment", "Ajustement"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="stock_movements"
    )
    product = models.ForeignKey(
        Produit, on_delete=models.PROTECT, related_name="movements"
    )
    movement_type = models.CharField(max_length=12, choices=MovementType.choices)
    quantity = models.DecimalField(
        max_digits=14, decimal_places=3, validators=[MinValueValidator(0.001)]
    )
    reference = models.CharField(max_length=100, blank=True)
    note = models.CharField(max_length=500, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class PurchaseOrder(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        SUBMITTED = "submitted", "Soumise"
        APPROVED = "approved", "Approuvée"
        RECEIVED = "received", "Réceptionnée"
        CANCELLED = "cancelled", "Annulée"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="purchase_orders"
    )
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="purchase_orders"
    )
    reference = models.CharField(max_length=80)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    expected_at = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_purchase_orders"
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="approved_purchase_orders",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    received_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "reference"], name="unique_purchase_order_reference"
            )
        ]


class PurchaseOrderLine(models.Model):
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name="lines"
    )
    product = models.ForeignKey(
        Produit, on_delete=models.PROTECT, related_name="purchase_order_lines"
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=18, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["purchase_order", "product"], name="unique_product_per_purchase_order"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0) & models.Q(unit_cost__gte=0),
                name="purchase_line_positive_quantity_nonnegative_cost",
            ),
        ]


class Task(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "À faire"
        IN_PROGRESS = "in_progress", "En cours"
        DONE = "done", "Terminée"
        CANCELLED = "cancelled", "Annulée"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="tasks"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tasks",
    )
    due_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_tasks"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["status", "due_at", "-created_at"]

    @property
    def is_overdue(self):
        return bool(self.due_at and self.due_at < timezone.now() and self.status != self.Status.DONE)


class Notification(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="notifications"
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class ActivityLog(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="activity_logs"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    action = models.CharField(max_length=40)
    object_type = models.CharField(max_length=120)
    object_id = models.CharField(max_length=80, blank=True)
    summary = models.CharField(max_length=255)
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class InternalMessage(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sent_messages"
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="received_messages"
    )
    subject = models.CharField(max_length=200)
    body = models.TextField()
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class CalendarEvent(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="calendar_events"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]


class AccountingAccount(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="accounting_accounts"
    )
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=180)
    account_type = models.CharField(max_length=30)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"], name="unique_account_code_per_org"
            )
        ]


class AccountingJournal(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="accounting_journals"
    )
    code = models.CharField(max_length=12)
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"], name="unique_journal_code_per_org"
            )
        ]


class JurisdictionRuleSet(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="jurisdiction_rule_sets"
    )
    country_code = models.CharField(max_length=2)
    tax_regime = models.CharField(max_length=80)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    payroll_rules = models.JSONField(default=dict, blank=True)
    tax_rules = models.JSONField(default=dict, blank=True)
    source_label = models.CharField(max_length=180)
    source_url = models.URLField(max_length=500, blank=True)
    verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_rule_sets"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from", "country_code", "tax_regime"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(effective_to__isnull=True)
                    | models.Q(effective_to__gte=models.F("effective_from"))
                ),
                name="rule_set_valid_effective_period",
            ),
            models.UniqueConstraint(
                fields=["organization", "country_code", "tax_regime", "effective_from"],
                name="unique_rule_set_start_per_regime",
            ),
        ]


class AccountingEntry(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="accounting_entries"
    )
    journal = models.ForeignKey(
        AccountingJournal, on_delete=models.PROTECT, related_name="entries"
    )
    reference = models.CharField(max_length=80)
    description = models.CharField(max_length=255)
    entry_date = models.DateField()
    debit = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    credit = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-entry_date", "-id"]


class AccountingTransaction(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        POSTED = "posted", "Comptabilisée"
        REVERSED = "reversed", "Extournée"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="accounting_transactions"
    )
    journal = models.ForeignKey(
        AccountingJournal, on_delete=models.PROTECT, related_name="transactions"
    )
    reversal_of = models.OneToOneField(
        "self", on_delete=models.PROTECT, related_name="reversal",
        null=True, blank=True,
    )
    reference = models.CharField(max_length=80)
    description = models.CharField(max_length=255)
    entry_date = models.DateField()
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DRAFT
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="accounting_transactions"
    )
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="posted_accounting_transactions", null=True, blank=True,
    )
    posted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-entry_date", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "reference"],
                name="unique_accounting_transaction_reference",
            )
        ]


class AccountingLine(models.Model):
    transaction = models.ForeignKey(
        AccountingTransaction, on_delete=models.CASCADE, related_name="lines"
    )
    account = models.ForeignKey(
        AccountingAccount, on_delete=models.PROTECT, related_name="transaction_lines"
    )
    description = models.CharField(max_length=255, blank=True)
    debit = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    credit = models.DecimalField(max_digits=18, decimal_places=2, default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    (models.Q(debit__gt=0) & models.Q(credit=0))
                    | (models.Q(credit__gt=0) & models.Q(debit=0))
                ),
                name="accounting_line_exactly_one_side",
            )
        ]


class BankAccount(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="bank_accounts"
    )
    name = models.CharField(max_length=120)
    bank_name = models.CharField(max_length=180, blank=True)
    account_last4 = models.CharField(max_length=4, blank=True)
    currency = models.CharField(max_length=3, default="XOF")
    opening_balance = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    accounting_account = models.ForeignKey(
        AccountingAccount, on_delete=models.PROTECT, null=True, blank=True,
        related_name="bank_accounts",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]


class BankStatementLine(models.Model):
    account = models.ForeignKey(
        BankAccount, on_delete=models.CASCADE, related_name="statement_lines"
    )
    transaction_date = models.DateField()
    reference = models.CharField(max_length=100, blank=True)
    description = models.CharField(max_length=255)
    debit = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    credit = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    accounting_transaction = models.ForeignKey(
        AccountingTransaction, on_delete=models.PROTECT, null=True, blank=True,
        related_name="bank_statement_matches",
    )
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-transaction_date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    (models.Q(debit__gt=0) & models.Q(credit=0))
                    | (models.Q(credit__gt=0) & models.Q(debit=0))
                ),
                name="bank_statement_line_exactly_one_side",
            ),
            models.UniqueConstraint(
                fields=["account", "transaction_date", "reference", "debit", "credit"],
                name="unique_bank_statement_line",
            ),
        ]


class ProcurementTender(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        OPEN = "open", "Ouvert"
        CLOSED = "closed", "Clôturé"
        AWARDED = "awarded", "Attribué"
        CANCELLED = "cancelled", "Annulé"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="tenders"
    )
    reference = models.CharField(max_length=80)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    closes_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    awarded_bid = models.OneToOneField(
        "TenderBid", on_delete=models.PROTECT, null=True, blank=True,
        related_name="awarded_tender",
    )
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "reference"], name="unique_tender_reference_per_org"
            )
        ]


class TenderBid(models.Model):
    tender = models.ForeignKey(
        ProcurementTender, on_delete=models.CASCADE, related_name="bids"
    )
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="tender_bids")
    amount = models.DecimalField(
        max_digits=18, decimal_places=2, validators=[MinValueValidator(0)]
    )
    currency = models.CharField(max_length=3)
    proposal = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["amount", "submitted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["tender", "supplier"], name="unique_supplier_bid_per_tender"
            ),
            models.CheckConstraint(condition=models.Q(amount__gte=0), name="tender_bid_nonnegative"),
        ]


def organization_document_path(instance, filename):
    return f"organization-documents/{instance.organization_id}/{uuid.uuid4().hex}"


class OrganizationDocument(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="documents"
    )
    title = models.CharField(max_length=180)
    category = models.CharField(max_length=60, blank=True)
    original_filename = models.CharField(max_length=255)
    file = models.FileField(upload_to=organization_document_path, max_length=255)
    content_type = models.CharField(max_length=100)
    file_size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]


class Equipment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "En service"
        MAINTENANCE = "maintenance", "En maintenance"
        RETIRED = "retired", "Retiré"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="equipment"
    )
    code = models.CharField(max_length=50)
    name = models.CharField(max_length=180)
    location = models.CharField(max_length=180, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    acquired_at = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"], name="unique_equipment_code_per_org"
            )
        ]


class MaintenanceWorkOrder(models.Model):
    class WorkType(models.TextChoices):
        PREVENTIVE = "preventive", "Préventive"
        CORRECTIVE = "corrective", "Corrective"

    class Status(models.TextChoices):
        OPEN = "open", "À planifier"
        IN_PROGRESS = "in_progress", "En cours"
        COMPLETED = "completed", "Terminée"
        CANCELLED = "cancelled", "Annulée"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="maintenance_work_orders"
    )
    equipment = models.ForeignKey(
        Equipment, on_delete=models.PROTECT, related_name="work_orders"
    )
    work_type = models.CharField(max_length=12, choices=WorkType.choices)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["status", "scheduled_at", "-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(cost__gte=0), name="maintenance_cost_nonnegative")
        ]


class RecruitmentApplication(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "received", "Reçue"
        SCREENING = "screening", "Présélection"
        INTERVIEW = "interview", "Entretien"
        OFFERED = "offered", "Offre"
        HIRED = "hired", "Embauchée"
        REJECTED = "rejected", "Refusée"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="applications"
    )
    position = models.CharField(max_length=180)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.RECEIVED
    )
    notes = models.TextField(blank=True)
    employee = models.OneToOneField(
        Employe, on_delete=models.PROTECT, null=True, blank=True,
        related_name="recruitment_application",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class BillOfMaterials(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="bills_of_materials"
    )
    product = models.ForeignKey(
        Produit, on_delete=models.PROTECT, related_name="bills_of_materials"
    )
    code = models.CharField(max_length=60)
    name = models.CharField(max_length=180)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"], name="unique_bom_code_per_org"
            )
        ]


class BillOfMaterialsLine(models.Model):
    bill_of_materials = models.ForeignKey(
        BillOfMaterials, on_delete=models.CASCADE, related_name="lines"
    )
    component = models.ForeignKey(
        Produit, on_delete=models.PROTECT, related_name="bom_component_lines"
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["bill_of_materials", "component"],
                name="unique_component_per_bom",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="bom_line_quantity_positive"
            ),
        ]


class ProductionOrder(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planifié"
        IN_PROGRESS = "in_progress", "En cours"
        COMPLETED = "completed", "Terminé"
        CANCELLED = "cancelled", "Annulé"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="production_orders"
    )
    bill_of_materials = models.ForeignKey(
        BillOfMaterials, on_delete=models.PROTECT, related_name="production_orders"
    )
    reference = models.CharField(max_length=80)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PLANNED
    )
    component_snapshot = models.JSONField(default=list)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "reference"],
                name="unique_production_reference_per_org",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="production_order_quantity_positive",
            ),
        ]


class PayrollRun(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        APPROVED = "approved", "Validée"
        PAID = "paid", "Payée"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="payroll_runs"
    )
    period_start = models.DateField()
    period_end = models.DateField()
    rule_set = models.ForeignKey(
        JurisdictionRuleSet, on_delete=models.PROTECT, related_name="payroll_runs",
        null=True, blank=True,
    )
    rules_snapshot = models.JSONField(default=dict)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payroll_runs"
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="approved_payroll_runs",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-period_start", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "period_start", "period_end"],
                name="unique_payroll_period_per_org",
            ),
            models.CheckConstraint(
                condition=models.Q(period_end__gte=models.F("period_start")),
                name="payroll_end_on_or_after_start",
            ),
        ]


class Payslip(models.Model):
    payroll_run = models.ForeignKey(
        PayrollRun, on_delete=models.CASCADE, related_name="payslips"
    )
    employee = models.ForeignKey(
        Employe, on_delete=models.PROTECT, related_name="payslips"
    )
    base_salary = models.DecimalField(max_digits=18, decimal_places=2)
    bonuses = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    overtime_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    gross_pay = models.DecimalField(max_digits=18, decimal_places=2)
    income_tax = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    social_contributions = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    employer_contributions = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    calculation_details = models.JSONField(default=dict, blank=True)
    other_deductions = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    net_pay = models.DecimalField(max_digits=18, decimal_places=2)
    currency = models.CharField(max_length=3, default="XOF")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["payroll_run", "employee"], name="unique_employee_per_payroll_run"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(base_salary__gte=0)
                    & models.Q(bonuses__gte=0)
                    & models.Q(overtime_amount__gte=0)
                    & models.Q(gross_pay__gte=0)
                    & models.Q(income_tax__gte=0)
                    & models.Q(social_contributions__gte=0)
                    & models.Q(employer_contributions__gte=0)
                    & models.Q(other_deductions__gte=0)
                    & models.Q(net_pay__gte=0)
                ),
                name="payslip_amounts_nonnegative",
            ),
        ]


class TaxDeclaration(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        FILED = "filed", "Déclarée"
        PAID = "paid", "Payée"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="tax_declarations"
    )
    tax_type = models.CharField(max_length=40)
    period_start = models.DateField()
    period_end = models.DateField()
    due_date = models.DateField()
    rule_set = models.ForeignKey(
        JurisdictionRuleSet, on_delete=models.PROTECT, related_name="tax_declarations",
        null=True, blank=True,
    )
    rules_snapshot = models.JSONField(default=dict)
    rate_applied = models.DecimalField(max_digits=8, decimal_places=6, default=0)
    recoverable_tax = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    taxable_base = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    amount_due = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    currency = models.CharField(max_length=3, default="XOF")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    filed_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(taxable_base__gte=0)
                    & models.Q(amount_due__gte=0)
                    & models.Q(recoverable_tax__gte=0)
                ),
                name="tax_declaration_amounts_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(period_end__gte=models.F("period_start")),
                name="tax_period_end_on_or_after_start",
            ),
        ]


class TwoFactorCredential(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="two_factor"
    )
    encrypted_secret = models.TextField()
    recovery_code_hashes = models.JSONField(default=list, blank=True)
    is_enabled = models.BooleanField(default=False)
    last_verified_counter = models.BigIntegerField(default=-1)
    created_at = models.DateTimeField(auto_now_add=True)
    enabled_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Authentification à deux facteurs de {self.user}"


class EmailVerification(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="email_verification"
    )
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    last_sent_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Validation e-mail de {self.user}"
