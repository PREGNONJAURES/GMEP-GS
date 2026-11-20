from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import OrganizationMembership


class HasOrganizationMembership(BasePermission):
    message = "Aucun accès actif à cette société."

    def has_permission(self, request, view):
        return request.user.is_authenticated and OrganizationMembership.objects.filter(
            user=request.user,
            is_active=True,
        ).exists()


class OrganizationRolePermission(BasePermission):
    message = "Votre rôle ne permet pas cette opération."

    write_roles = {
        "ClientViewSet": {"admin", "director", "sales"},
        "SalesOrderViewSet": {"admin", "director", "sales", "accountant"},
        "ProductViewSet": {"admin", "director", "storekeeper"},
        "StockMovementViewSet": {"admin", "director", "storekeeper"},
        "SupplierViewSet": {"admin", "director", "accountant", "storekeeper"},
        "BankAccountViewSet": {"admin", "director", "accountant"},
        "BankStatementLineViewSet": {"admin", "director", "accountant"},
        "ProcurementTenderViewSet": {"admin", "director", "accountant", "storekeeper"},
        "TenderBidViewSet": {"admin", "director", "accountant", "storekeeper"},
        "OrganizationDocumentViewSet": {
            "admin", "director", "accountant", "hr", "storekeeper", "sales"
        },
        "EmployeeViewSet": {"admin", "director", "hr"},
        "TaskViewSet": {"admin", "director", "hr", "accountant", "storekeeper", "sales"},
        "CalendarEventViewSet": {"admin", "director", "hr", "accountant", "storekeeper", "sales"},
        "InternalMessageViewSet": {"admin", "director", "hr", "accountant", "storekeeper", "sales"},
        "AccountingTransactionViewSet": {"admin", "director", "accountant"},
        "AccountingAccountViewSet": {"admin", "accountant"},
        "AccountingJournalViewSet": {"admin", "accountant"},
        "PayrollRunViewSet": {"admin", "director", "accountant", "hr"},
        "TaxDeclarationViewSet": {"admin", "director", "accountant"},
        "PurchaseOrderViewSet": {"admin", "director", "accountant", "storekeeper"},
        "EquipmentViewSet": {"admin", "director", "storekeeper"},
        "MaintenanceWorkOrderViewSet": {"admin", "director", "storekeeper"},
        "JurisdictionRuleSetViewSet": {"admin", "director"},
        "BillOfMaterialsViewSet": {"admin", "director", "storekeeper"},
        "ProductionOrderViewSet": {"admin", "director", "storekeeper"},
        "RecruitmentApplicationViewSet": {"admin", "director", "hr"},
    }

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True

        model_name = view.__class__.__name__
        allowed_roles = self.write_roles.get(model_name, set())
        if request.method == "DELETE":
            allowed_roles = {"admin"}

        organization_id = request.headers.get("X-Organization-ID")
        memberships = OrganizationMembership.objects.filter(
            user=request.user,
            is_active=True,
        )
        if organization_id:
            memberships = memberships.filter(organization_id=organization_id)
        else:
            memberships = memberships.order_by("joined_at")
        return memberships.filter(role__in=allowed_roles).exists()
