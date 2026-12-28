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

SMALL_BUSINESS_SECTOR_MODULES = {
    "commerce": {"clients", "products", "sales", "accounting", "reporting"},
    "accounting": {"accounting", "banking", "tax", "documents", "reporting"},
    "finance": {"accounting", "banking", "payroll", "tax", "reporting"},
    "services": {"clients", "documents", "accounting", "reporting"},
    "consulting": {"clients", "documents", "accounting", "reporting"},
    "it": {"clients", "maintenance", "purchases", "accounting"},
    "telecommunications": {"clients", "products", "sales", "maintenance", "reporting"},
    "logistics": {"products", "purchases", "clients", "maintenance", "reporting"},
    "transport": {"clients", "sales", "maintenance", "payroll", "reporting"},
    "agriculture": {"products", "purchases", "production", "maintenance", "accounting"},
    "agrifood": {"production", "products", "purchases", "sales", "reporting"},
    "livestock": {"products", "production", "purchases", "maintenance", "accounting"},
    "construction": {"purchases", "maintenance", "payroll", "accounting"},
    "light_industry": {"production", "products", "maintenance", "purchases", "reporting"},
    "electricity": {"clients", "products", "purchases", "accounting"},
    "solar_energy": {"clients", "products", "purchases", "maintenance", "reporting"},
    "real_estate": {"clients", "documents", "accounting", "reporting"},
    "health": {"clients", "products", "payroll", "documents", "accounting"},
    "education": {"clients", "payroll", "documents", "accounting"},
    "crafts": {"products", "production", "sales", "purchases", "accounting"},
    "events": {"clients", "purchases", "products", "reporting"},
    "beauty": {"clients", "products", "sales", "accounting"},
    "other": {"reporting", "clients", "products", "accounting"},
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
        defaults = set(MODULES)
        if membership.organization.organization_type == "small":
            defaults = SMALL_BUSINESS_SECTOR_MODULES.get(
                membership.organization.sector, set()
            )
        return defaults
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
    available = default_modules_for(membership) | (set(granted) & set(MODULES))
    if membership.organization.organization_type == "small":
        sector_modules = SMALL_BUSINESS_SECTOR_MODULES.get(
            membership.organization.sector, set()
        )
        available &= sector_modules
    return available
