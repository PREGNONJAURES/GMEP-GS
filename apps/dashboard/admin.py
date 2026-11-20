from django.contrib import admin

from .models import (
    AccountingAccount,
    AccountingEntry,
    AccountingJournal,
    ActivityLog,
    BankAccount,
    BillOfMaterials,
    CalendarEvent,
    Client,
    CommandeVente,
    Employe,
    InternalMessage,
    Notification,
    Organization,
    OrganizationMembership,
    Produit,
    ProductionOrder,
    RecruitmentApplication,
    StockMovement,
    Supplier,
    Task,
    UserProfile,
)


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "default_currency", "created_at")
    search_fields = ("name", "legal_name", "email", "tax_id")


@admin.register(OrganizationMembership)
class OrganizationMembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "organization", "role", "is_active", "joined_at")
    list_filter = ("role", "is_active", "organization")
    search_fields = ("user__email", "user__first_name", "user__last_name")


admin.site.register(UserProfile)
admin.site.register(AccountingAccount)
admin.site.register(AccountingJournal)
admin.site.register(AccountingEntry)
admin.site.register(BankAccount)
admin.site.register(CalendarEvent)
admin.site.register(InternalMessage)
admin.site.register(Notification)
admin.site.register(RecruitmentApplication)
admin.site.register(BillOfMaterials)
admin.site.register(ProductionOrder)
admin.site.register(StockMovement)
admin.site.register(Task)


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("organization", "code_client", "raison_sociale", "telephone", "email")
    list_filter = ("organization", "is_active")
    search_fields = ("code_client", "raison_sociale", "email")


@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ("organization", "code", "designation", "prix_vente", "stock_actuel")
    list_filter = ("organization", "is_active")
    search_fields = ("code", "designation")


@admin.register(CommandeVente)
class CommandeVenteAdmin(admin.ModelAdmin):
    list_display = ("organization", "numero", "client", "montant", "status", "date_creation")
    search_fields = ("numero",)
    list_filter = ("organization", "status", "currency")
    ordering = ("-date_creation",)


@admin.register(Employe)
class EmployeAdmin(admin.ModelAdmin):
    list_display = ("organization", "matricule", "nom", "prenom", "fonction", "is_active")
    search_fields = ("matricule", "nom", "prenom")
    list_filter = ("organization", "is_active")


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("organization", "code", "name", "email", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("code", "name", "email")


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("organization", "actor", "action", "object_type", "created_at")
    list_filter = ("organization", "action", "created_at")
    search_fields = ("summary", "object_type", "object_id", "actor__email")
    readonly_fields = (
        "organization", "actor", "action", "object_type", "object_id",
        "summary", "changes", "ip_address", "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
