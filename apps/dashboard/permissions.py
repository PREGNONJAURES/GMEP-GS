from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import OrganizationMembership
from .module_access import active_membership, available_modules, module_for_path


class IsAuthenticated(BasePermission):
    message = "L'authentification est requise."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        path = request.path
        if path.startswith("/api/auth/mfa/") or path == "/api/auth/me/":
            return True
        if path.startswith("/api/auth/"):
            return True
        membership = active_membership(request)
        if path.startswith(("/api/dashboard/", "/api/search/", "/api/assistant/")):
            return bool(
                membership
                and membership.role in {
                    OrganizationMembership.Role.ADMIN,
                    OrganizationMembership.Role.DIRECTOR,
                }
            )
        module = module_for_path(path)
        return module is None or bool(
            membership and module in available_modules(membership)
        )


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
        "OrganizationViewSet": {"admin", "director"},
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
        "NotificationViewSet": {"admin", "director", "hr", "accountant", "storekeeper", "sales"},
        "ActivityLogViewSet": {"admin", "director"},
    }

    def has_permission(self, request, view):
        model_name = view.__class__.__name__
        allowed_roles = set(self.write_roles.get(model_name, set()))
        if request.method in SAFE_METHODS:
            allowed_roles.update({"admin", "director"})
            if model_name == "EmployeeViewSet":
                allowed_roles.add("accountant")
        elif request.method == "DELETE":
            allowed_roles = {"admin"}

        organization_id = request.headers.get("X-Organization-ID")
        memberships = OrganizationMembership.objects.filter(
            user=request.user,
            is_active=True,
        )
        membership = (
            memberships.filter(organization_id=organization_id).first()
            if organization_id
            else memberships.order_by("joined_at").first()
        )
        if membership is None:
            return False
        module = module_for_path(request.path)
        if (
            module
            and module in (membership.approved_modules or [])
            and request.method != "DELETE"
        ):
            return True
        return membership.role in allowed_roles
