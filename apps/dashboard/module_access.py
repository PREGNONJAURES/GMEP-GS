from .models import OrganizationMembership, UserProfile


MODULES = {
    "accounting": "Comptabilité",
    "payroll": "Paie",
    "tax": "Fiscalité",
    "purchases": "Achats",
    "tenders": "Appels d’offres",
    "banking": "Banque",
    "documents": "Documents",
    "clients": "Clients",
    "sales": "Ventes",
    "products": "Stocks",
    "maintenance": "Maintenance",
    "production": "Production",
    "recruitment": "Ressources humaines et recrutement",
    "reporting": "Reporting",
    "legal_rules": "Barèmes légaux",
}

DOMAIN_MODULES = {
    "accounting": {"accounting", "payroll", "tax", "purchases", "banking", "documents"},
    "human_resources": {"payroll", "recruitment", "documents"},
    "sales": {"clients", "sales", "documents"},
    "operations": {
        "purchases", "tenders", "products", "maintenance", "production", "documents"
    },
}

ROLE_DOMAINS = {
    OrganizationMembership.Role.ACCOUNTANT: "accounting",
    OrganizationMembership.Role.HR: "human_resources",
    OrganizationMembership.Role.SALES: "sales",
    OrganizationMembership.Role.STOREKEEPER: "operations",
}

PATH_MODULES = (
    ("/api/accounting/", "accounting"),
    ("/api/payroll/", "payroll"),
    ("/api/tax/", "tax"),
    ("/api/purchase-orders/", "purchases"),
    ("/api/tenders/", "tenders"),
    ("/api/tender-bids/", "tenders"),
    ("/api/bank/", "banking"),
    ("/api/documents/", "documents"),
    ("/api/data/clients/", "clients"),
    ("/api/clients/", "clients"),
    ("/api/employees/", "recruitment"),
    ("/api/suppliers/", "purchases"),
    ("/api/sales-orders/", "sales"),
    ("/api/data/products/", "products"),
    ("/api/products/", "products"),
    ("/api/stock-movements/", "products"),
    ("/api/equipment/", "maintenance"),
    ("/api/maintenance/", "maintenance"),
    ("/api/production/", "production"),
    ("/api/recruitment/", "recruitment"),
    ("/api/reporting/", "reporting"),
    ("/api/legal/rule-sets/", "legal_rules"),
    ("/api/tasks/", "documents"),
    ("/api/notifications/", "documents"),
    ("/api/messages/", "documents"),
    ("/api/calendar/", "documents"),
)


def module_for_path(path):
    for prefix, module in PATH_MODULES:
        if path.startswith(prefix):
            return module
    return None


def active_membership(request):
    memberships = OrganizationMembership.objects.filter(
        user=request.user,
        is_active=True,
    )
    organization_id = request.headers.get("X-Organization-ID")
    if organization_id:
        return memberships.filter(organization_id=organization_id).first()
    return memberships.order_by("joined_at").first()


def default_modules_for(membership):
    if membership.role in {
        OrganizationMembership.Role.ADMIN,
        OrganizationMembership.Role.DIRECTOR,
    }:
        return set(MODULES)
    try:
        domain = membership.user.profile.service_domain
    except UserProfile.DoesNotExist:
        domain = ""
    if domain not in DOMAIN_MODULES:
        domain = ROLE_DOMAINS.get(membership.role, "")
    return DOMAIN_MODULES.get(domain, set())


def available_modules(membership):
    granted = membership.approved_modules
    if not isinstance(granted, list):
        granted = []
    return default_modules_for(membership) | (set(granted) & set(MODULES))
