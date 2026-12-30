from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView
from apps.dashboard.api import RateLimitedTokenObtainPairView, RateLimitedTokenRefreshView

from .views import DashboardPageView, frontend_asset
from apps.dashboard import api as account_api

urlpatterns = [
    path("", DashboardPageView.as_view(), name="home"),
    path("admin/", admin.site.urls),
    path("api/auth/csrf/", account_api.csrf_token, name="csrf-token"),
    path("api/reference/countries/", account_api.iso_countries, name="iso-countries"),
    path("api/auth/register/", account_api.register, name="register"),
    path(
        "api/auth/register/small-business/",
        account_api.register_small_business,
        name="register-small-business",
    ),
    path(
        "api/auth/register/employee/",
        account_api.register_employee,
        name="register-employee",
    ),
    path(
        "api/auth/verify-email/",
        account_api.verify_employee_email,
        name="verify-employee-email",
    ),
    path(
        "api/auth/resend-verification/",
        account_api.resend_employee_verification,
        name="resend-employee-verification",
    ),
    path(
        "api/auth/company-code/",
        account_api.rotate_company_code,
        name="rotate-company-code",
    ),
    path(
        "api/auth/team-progress/",
        account_api.team_progress,
        name="team-progress",
    ),
    path("api/auth/module-access/", account_api.module_access, name="module-access"),
    path(
        "api/auth/module-access/<int:request_id>/decision/",
        account_api.decide_module_access,
        name="module-access-decision",
    ),
    path("api/auth/login/", account_api.session_login, name="session-login"),
    path("api/auth/logout/", account_api.session_logout, name="session-logout"),
    path("api/auth/me/", account_api.current_user, name="current-user"),
    path("api/auth/mfa/verify/", account_api.session_mfa_verify, name="session-mfa-verify"),
    path("api/auth/mfa/status/", account_api.two_factor_status, name="mfa-status"),
    path("api/auth/mfa/setup/", account_api.two_factor_setup, name="mfa-setup"),
    path("api/auth/mfa/confirm/", account_api.two_factor_confirm, name="mfa-confirm"),
    path("api/auth/mfa/disable/", account_api.two_factor_disable, name="mfa-disable"),
    path(
        "api/auth/mfa/enroll/start/",
        account_api.start_mfa_enrollment,
        name="mfa-enroll-start",
    ),
    path(
        "api/auth/mfa/enroll/finish/",
        account_api.finish_mfa_enrollment,
        name="mfa-enroll-finish",
    ),
    path("api/auth/password-reset/", account_api.password_reset_request, name="password-reset"),
    path("api/auth/password-reset/confirm/", account_api.password_reset_confirm, name="password-reset-confirm"),
    path("api/auth/password-change/", account_api.password_change, name="password-change"),
    path(
        "password-reset/<uidb64>/<token>/",
        TemplateView.as_view(template_name="password_reset_confirm.html"),
        name="password_reset_confirm",
    ),
    path("api/token/", RateLimitedTokenObtainPairView.as_view(), name="token-obtain-pair"),
    path("api/token/refresh/", RateLimitedTokenRefreshView.as_view(), name="token-refresh"),
    path("api/", include("apps.dashboard.urls")),
    path(
        "images/Designer.png",
        frontend_asset,
        {"asset_path": "images/Designer.png"},
    ),
    path("api.js", frontend_asset, {"asset_path": "api.js"}),
    path("login.js", frontend_asset, {"asset_path": "login.js"}),
    path("ui.js", frontend_asset, {"asset_path": "ui.js"}),
    path("home-visuals.js", frontend_asset, {"asset_path": "home-visuals.js"}),
    path("password-reset.js", frontend_asset, {"asset_path": "password-reset.js"}),
    path("gs.css", frontend_asset, {"asset_path": "gs.css"}),
    path(
        "api/dashboard/dashboard.js",
        frontend_asset,
        {"asset_path": "api/dashboard/dashboard.js"},
    ),
    path(
        "api/dashboard/legal-rules.js",
        frontend_asset,
        {"asset_path": "api/dashboard/legal-rules.js"},
    ),
    path(
        "api/dashboard/modules.js",
        frontend_asset,
        {"asset_path": "api/dashboard/modules.js"},
    ),
    path(
        "api/dashboard/small-business-sectors.js",
        frontend_asset,
        {"asset_path": "api/dashboard/small-business-sectors.js"},
    ),
]