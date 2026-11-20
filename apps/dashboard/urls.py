from django.urls import path
from rest_framework.routers import DefaultRouter

from . import api
from .viewsets import (
    AccountingAccountViewSet,
    AccountingJournalViewSet,
    AccountingTransactionViewSet,
    ActivityLogViewSet,
    BillOfMaterialsViewSet,
    BankAccountViewSet,
    BankStatementLineViewSet,
    CalendarEventViewSet,
    ClientViewSet,
    EmployeeViewSet,
    InternalMessageViewSet,
    JurisdictionRuleSetViewSet,
    NotificationViewSet,
    OrganizationViewSet,
    OrganizationDocumentViewSet,
    PayrollRunViewSet,
    ProductionOrderViewSet,
    PurchaseOrderViewSet,
    ProcurementTenderViewSet,
    ProductViewSet,
    SalesOrderViewSet,
    StockMovementViewSet,
    SupplierViewSet,
    TaskViewSet,
    TenderBidViewSet,
    TaxDeclarationViewSet,
    EquipmentViewSet,
    MaintenanceWorkOrderViewSet,
    RecruitmentApplicationViewSet,
)
from .views import assistant

app_name = "dashboard"

router = DefaultRouter()
router.register("organization", OrganizationViewSet, basename="organization")
router.register("accounting/accounts", AccountingAccountViewSet, basename="accounting-account")
router.register("accounting/journals", AccountingJournalViewSet, basename="accounting-journal")
router.register("accounting/entries", AccountingTransactionViewSet, basename="accounting-entry")
router.register("payroll/runs", PayrollRunViewSet, basename="payroll-run")
router.register("tax/declarations", TaxDeclarationViewSet, basename="tax-declaration")
router.register("legal/rule-sets", JurisdictionRuleSetViewSet, basename="legal-rule-set")
router.register("production/boms", BillOfMaterialsViewSet, basename="production-bom")
router.register("production/orders", ProductionOrderViewSet, basename="production-order")
router.register("recruitment/applications", RecruitmentApplicationViewSet, basename="recruitment-application")
router.register("clients", ClientViewSet, basename="client")
router.register("products", ProductViewSet, basename="product")
router.register("sales-orders", SalesOrderViewSet, basename="sales-order")
router.register("employees", EmployeeViewSet, basename="employee")
router.register("suppliers", SupplierViewSet, basename="supplier")
router.register("stock-movements", StockMovementViewSet, basename="stock-movement")
router.register("purchase-orders", PurchaseOrderViewSet, basename="purchase-order")
router.register("bank/accounts", BankAccountViewSet, basename="bank-account")
router.register("bank/statement-lines", BankStatementLineViewSet, basename="bank-statement-line")
router.register("tenders", ProcurementTenderViewSet, basename="tender")
router.register("tender-bids", TenderBidViewSet, basename="tender-bid")
router.register("documents", OrganizationDocumentViewSet, basename="organization-document")
router.register("equipment", EquipmentViewSet, basename="equipment")
router.register("maintenance/work-orders", MaintenanceWorkOrderViewSet, basename="maintenance-work-order")
router.register("tasks", TaskViewSet, basename="task")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("messages", InternalMessageViewSet, basename="message")
router.register("calendar", CalendarEventViewSet, basename="calendar")
router.register("activity", ActivityLogViewSet, basename="activity")

urlpatterns = [
    path("dashboard/kpis/", api.dashboard_kpis, name="dashboard-kpis"),
    path("dashboard/overview/", api.dashboard_overview, name="dashboard-overview"),
    path("data/<str:resource>/template/", api.data_import_template, name="data-import-template"),
    path("data/<str:resource>/export/", api.data_export, name="data-export"),
    path("data/<str:resource>/import/", api.data_import, name="data-import"),
    path("bank/statement-import/", api.bank_statement_import, name="bank-statement-import"),
    path("documents/<int:pk>/download/", api.download_document, name="document-download"),
    path("accounting/trial-balance/", api.accounting_trial_balance, name="accounting-trial-balance"),
    path("reporting/summary/", api.reporting_summary, name="reporting-summary"),
    path("reporting/trends/", api.reporting_trends, name="reporting-trends"),
    path("search/", api.global_search, name="global-search"),
    path("assistant/", assistant, name="assistant"),
    *router.urls,
]
