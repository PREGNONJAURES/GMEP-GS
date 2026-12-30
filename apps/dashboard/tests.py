import json
import re
import tempfile
import time
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch
from urllib.parse import urlparse

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client as DjangoClient
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import (
    ActivityLog,
    AccountingAccount,
    AccountingJournal,
    AccountingLine,
    AccountingTransaction,
    BankAccount,
    BankStatementLine,
    BillOfMaterials,
    Client,
    Employe,
    Equipment,
    EmailVerification,
    Organization,
    OrganizationDocument,
    OrganizationMembership,
    PayrollRun,
    Produit,
    PurchaseOrder,
    ProcurementTender,
    StockMovement,
    Supplier,
    TenderBid,
    TaxDeclaration,
    TwoFactorCredential,
    UserProfile,
    MaintenanceWorkOrder,
    ProductionOrder,
    RecruitmentApplication,
    CommandeVente,
)
from .security_services import (
    _totp,
    create_recovery_codes,
    encrypt_totp_secret,
    generate_totp_secret,
    verify_and_consume_recovery_code,
)
from .legal_rules import calculate_payroll
from .email_backend import ResendEmailBackend
from .module_access import available_modules

User = get_user_model()


class ResendEmailBackendTests(TestCase):
    @override_settings(
        EMAIL_API_KEY="test-api-key",
        DEFAULT_FROM_EMAIL="GMEP GS <noreply@example.com>",
    )
    def test_sends_plain_text_message_through_https_api(self):
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        message = mail.EmailMessage(
            "Validation de compte",
            "Votre code est 123456.",
            to=["employee@example.com"],
        )

        with patch(
            "apps.dashboard.email_backend.urlopen",
            return_value=response,
        ) as send_request:
            sent = ResendEmailBackend().send_messages([message])

        self.assertEqual(sent, 1)
        request = send_request.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.resend.com/emails")
        self.assertEqual(request.headers["Authorization"], "Bearer test-api-key")
        self.assertEqual(
            json.loads(request.data),
            {
                "from": "GMEP GS <noreply@example.com>",
                "to": ["employee@example.com"],
                "subject": "Validation de compte",
                "text": "Votre code est 123456.",
            },
        )

    @override_settings(EMAIL_API_KEY="")
    def test_missing_provider_key_raises_a_delivery_error(self):
        message = mail.EmailMessage(
            "Validation de compte",
            "Code",
            to=["employee@example.com"],
        )

        with self.assertRaisesRegex(OSError, "DJANGO_EMAIL_API_KEY"):
            ResendEmailBackend().send_messages([message])


def _enable_mfa_for_user(user):
    return TwoFactorCredential.objects.create(
        user=user,
        encrypted_secret=encrypt_totp_secret(generate_totp_secret()),
        is_enabled=True,
    )


class AccountFlowTests(TestCase):
    def setUp(self):
        self.client = DjangoClient(enforce_csrf_checks=True)
        cache.clear()
        self.csrf_token = self._get_csrf_token()

    def test_api_script_is_served_without_stale_browser_cache(self):
        response = self.client.get("/api.js?v=csrf-bootstrap-2")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")

    def test_homepage_designer_image_is_served(self):
        response = self.client.get("/images/Designer.png")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")

    def _get_csrf_token(self):
        response = self.client.get("/api/auth/csrf/")
        self.assertEqual(response.status_code, 200)
        return response.json()["csrfToken"]

    def test_home_page_sets_csrf_cookie_for_api_requests(self):
        client = DjangoClient(enforce_csrf_checks=True)
        home = client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("csrftoken", client.cookies)

        response = client.post(
            "/api/auth/login/",
            data=json.dumps({"email": "owner@example.com", "password": "invalid"}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
        )
        self.assertEqual(response.status_code, 401, response.content)
        self.assertEqual(response.json()["detail"], "Identifiants invalides.")

    def _post(self, path, payload, csrf_token=None):
        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf_token or self.csrf_token,
        )

    def test_api_csrf_failure_returns_json_error(self):
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({"email": "owner@example.com", "password": "invalid"}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN="invalid-token",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "csrf_failed")

    def test_registration_rejects_a_request_without_csrf(self):
        response = self.client.post(
            "/api/auth/register/",
            data=json.dumps({"email": "owner@example.com"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_registration_country_list_contains_iso_alpha_two_codes(self):
        response = self.client.get("/api/reference/countries/")
        self.assertEqual(response.status_code, 200)
        countries = response.json()["countries"]
        self.assertEqual(len(countries), 249)
        self.assertEqual(len(countries), len(set(countries)))
        self.assertIn("CI", countries)
        self.assertIn("US", countries)

    def test_registration_rejects_unknown_country_code(self):
        response = self._post(
            "/api/auth/register/",
            {
                "email": "owner@example.com",
                "password": "Secure-Password-491!",
                "first_name": "Awa",
                "last_name": "Diallo",
                "organization_name": "Société Exemple",
                "organization_country_code": "ZZ",
                "organization_tax_regime": "Régime local",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("organization_country_code", response.json())
        self.assertFalse(User.objects.filter(email="owner@example.com").exists())

    def test_registration_creates_user_and_organization_and_starts_session(self):
        response = self._post(
            "/api/auth/register/",
            {
                "email": "owner@example.com",
                "password": "Secure-Password-491!",
                "first_name": "Awa",
                "last_name": "Diallo",
                "phone": "+22500000000",
                "job_title": "Directrice",
                "organization_name": "Société Exemple",
                "organization_email": "contact@example.com",
                "organization_country_code": "CI",
                "organization_tax_regime": "standard",
            },
        )

        self.assertEqual(response.status_code, 201, response.content)
        user = User.objects.get(email="owner@example.com")
        membership = OrganizationMembership.objects.get(user=user)
        self.assertEqual(membership.role, OrganizationMembership.Role.ADMIN)
        self.assertEqual(membership.organization.name, "Société Exemple")
        self.assertTrue(self.client.session.get("_auth_user_id"))
        profile_response = self.client.get("/api/auth/me/")
        self.assertEqual(profile_response.status_code, 200, profile_response.content)
        self.assertEqual(
            profile_response.json()["memberships"][0]["approved_modules"],
            [],
        )

        self.client.logout()
        self.csrf_token = self._get_csrf_token()
        login_response = self._post(
            "/api/auth/login/",
            {"email": "owner@example.com", "password": "Secure-Password-491!"},
        )
        self.assertEqual(login_response.status_code, 200, login_response.content)
        login_profile = login_response.json()["user"]
        self.assertEqual(login_profile["memberships"][0]["role"], "admin")
        self.assertEqual(
            login_profile["memberships"][0]["organization_name"],
            "Société Exemple",
        )
        self.assertTrue(self.client.session.get("_auth_user_id"))
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        self.assertFalse(TwoFactorCredential.objects.filter(user=user).exists())

    def test_small_business_registration_creates_admin_and_private_company_code(self):
        response = self._post(
            "/api/auth/register/small-business/",
            {
                "email": "small-owner@example.com",
                "password": "Secure-Password-491!",
                "first_name": "Awa",
                "last_name": "Diallo",
                "address": "12 rue des Jardins, Abidjan",
                "phone": "+22500000000",
                "organization_name": "Petite entreprise",
                "sector": "commerce",
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        user = User.objects.get(email="small-owner@example.com")
        membership = OrganizationMembership.objects.get(user=user)
        self.assertEqual(membership.role, OrganizationMembership.Role.ADMIN)
        organization = membership.organization
        self.assertEqual(organization.address, "12 rue des Jardins, Abidjan")
        self.assertEqual(
            organization.organization_type,
            Organization.OrganizationType.SMALL,
        )
        self.assertEqual(organization.sector, Organization.Sector.COMMERCE)
        self.assertEqual(response.json()["organization"]["sector"], "commerce")
        self.assertNotEqual(
            organization.enrollment_code_hash,
            response.json()["enrollment_code"],
        )
        from django.contrib.auth.hashers import check_password

        self.assertTrue(
            check_password(
                response.json()["enrollment_code"],
                organization.enrollment_code_hash,
            )
        )

    def test_small_business_registration_rejects_unknown_sector(self):
        response = self._post(
            "/api/auth/register/small-business/",
            {
                "email": "small-sector@example.com",
                "password": "Secure-Password-491!",
                "first_name": "Awa",
                "last_name": "Diallo",
                "address": "12 rue des Jardins",
                "phone": "+22500000000",
                "organization_name": "Petite entreprise",
                "sector": "unknown-sector",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("sector", response.json())
        self.assertFalse(User.objects.filter(email="small-sector@example.com").exists())

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_employee_verification_can_be_resent_and_replaces_the_old_code(self):
        user = User.objects.create_user(
            username="pending-employee@example.com",
            email="pending-employee@example.com",
            password="Secure-Password-491!",
            first_name="Koffi",
            is_active=False,
        )
        verification = EmailVerification.objects.create(
            user=user,
            code_hash=make_password("111111"),
            expires_at=timezone.now() - timedelta(minutes=1),
            attempts=3,
            last_sent_at=timezone.now() - timedelta(minutes=2),
        )

        response = self._post(
            "/api/auth/resend-verification/",
            {"email": user.email},
        )

        self.assertEqual(response.status_code, 200, response.content)
        verification.refresh_from_db()
        self.assertGreater(verification.expires_at, timezone.now())
        self.assertEqual(verification.attempts, 0)
        new_code = re.search(r"\b\d{6}\b", mail.outbox[0].body).group(0)
        self.assertNotEqual(new_code, "111111")
        self.assertTrue(check_password(new_code, verification.code_hash))

        second_response = self._post(
            "/api/auth/resend-verification/",
            {"email": user.email},
        )
        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_failed_employee_verification_resend_keeps_previous_code(self):
        user = User.objects.create_user(
            username="pending-failure@example.com",
            email="pending-failure@example.com",
            password="Secure-Password-491!",
            is_active=False,
        )
        verification = EmailVerification.objects.create(
            user=user,
            code_hash=make_password("123456"),
            expires_at=timezone.now() + timedelta(minutes=5),
            last_sent_at=timezone.now() - timedelta(minutes=2),
        )
        previous_hash = verification.code_hash

        with patch(
            "apps.dashboard.api.send_mail",
            side_effect=OSError("Provider unavailable"),
        ):
            response = self._post(
                "/api/auth/resend-verification/",
                {"email": user.email},
            )

        self.assertEqual(response.status_code, 503)
        verification.refresh_from_db()
        self.assertEqual(verification.code_hash, previous_hash)

    def test_employee_verification_resend_does_not_disclose_unknown_addresses(self):
        response = self._post(
            "/api/auth/resend-verification/",
            {"email": "not-registered@example.com"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("not-registered@example.com", response.content.decode())

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_employee_registration_email_failure_is_json_and_rolls_back(self):
        from django.contrib.auth.hashers import make_password

        Organization.objects.create(
            name="Entreprise e-mail",
            enrollment_code_hash=make_password("company-key"),
        )
        payload = {
            "email": "employee-mail-failure@example.com",
            "password": "Secure-Password-491!",
            "password_confirm": "Secure-Password-491!",
            "first_name": "Awa",
            "last_name": "Diallo",
            "address": "Abidjan",
            "phone": "+22500000000",
            "job_title": "Comptable",
            "service_domain": "accounting",
            "preferred_language": "fr",
            "organization_name": "Entreprise e-mail",
            "company_code": "company-key",
        }

        with patch(
            "apps.dashboard.api.send_mail",
            side_effect=RuntimeError("Email backend misconfigured"),
        ):
            response = self._post("/api/auth/register/employee/", payload)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "L’e-mail de validation n’a pas pu être envoyé. Réessayez plus tard.")
        self.assertFalse(User.objects.filter(email=payload["email"]).exists())

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_employee_registration_requires_company_key_and_email_code(self):
        owner_response = self._post(
            "/api/auth/register/small-business/",
            {
                "email": "owner-team@example.com",
                "password": "Secure-Password-491!",
                "first_name": "Awa",
                "last_name": "Diallo",
                "address": "12 rue des Jardins",
                "phone": "+22500000000",
                "organization_name": "Entreprise Équipe",
                "sector": "services",
            },
        )
        self.assertEqual(owner_response.status_code, 201, owner_response.content)
        owner = User.objects.get(email="owner-team@example.com")
        _enable_mfa_for_user(owner)
        owner_client = DjangoClient(enforce_csrf_checks=True)
        owner_client.force_login(owner)
        owner_csrf = owner_client.get("/api/auth/csrf/").json()["csrfToken"]
        self.csrf_token = self._get_csrf_token()
        company_code = owner_response.json()["enrollment_code"]
        payload = {
            "email": "employee@example.com",
            "password": "employee@example.com#1",
            "password_confirm": "employee@example.com#1",
            "first_name": "Koffi",
            "last_name": "Konan",
            "address": "8 avenue du Port",
            "phone": "+22511111111",
            "job_title": "Comptable",
            "service_domain": "accounting",
            "preferred_language": "en",
            "organization_name": "Entreprise Équipe",
            "company_code": "wrong-key",
        }
        rejected = self._post("/api/auth/register/employee/", payload)
        self.assertEqual(rejected.status_code, 400)
        self.assertFalse(User.objects.filter(email="employee@example.com").exists())

        payload["company_code"] = company_code
        payload["password_confirm"] = "Different-Password-491!"
        mismatch = self._post("/api/auth/register/employee/", payload)
        self.assertEqual(mismatch.status_code, 400)
        self.assertIn("password_confirm", mismatch.json())
        self.assertFalse(User.objects.filter(email="employee@example.com").exists())
        payload["password_confirm"] = payload["password"]
        response = self._post("/api/auth/register/employee/", payload)
        self.assertEqual(response.status_code, 201, response.content)
        user = User.objects.get(email="employee@example.com")
        self.assertTrue(user.check_password(payload["password"]))
        self.assertFalse(user.is_active)
        membership = OrganizationMembership.objects.get(user=user)
        self.assertFalse(membership.is_active)
        verification = user.email_verification
        self.assertNotIn(mail.outbox[0].body.split(": ")[-1].strip(), verification.code_hash)
        code = re.search(r"\b\d{6}\b", mail.outbox[0].body).group(0)

        verified = self._post(
            "/api/auth/verify-email/",
            {"email": user.email, "code": code},
        )
        self.assertEqual(verified.status_code, 200, verified.content)
        user.refresh_from_db()
        membership.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(membership.is_active)
        self.assertEqual(membership.role, OrganizationMembership.Role.ACCOUNTANT)
        self.assertEqual(user.profile.service_domain, "accounting")
        self.assertEqual(user.profile.preferred_language, "en")
        self.assertEqual(self.client.get("/api/accounting/accounts/").status_code, 200)
        _enable_mfa_for_user(user)
        self.assertEqual(self.client.get("/api/clients/").status_code, 403)
        self.assertEqual(self.client.get("/api/accounting/accounts/").status_code, 200)
        self.assertEqual(self.client.get("/api/dashboard/kpis/").status_code, 403)
        self.client.logout()
        self.csrf_token = self._get_csrf_token()
        employee_login = self._post(
            "/api/auth/login/",
            {"email": user.email, "password": payload["password"]},
        )
        self.assertEqual(employee_login.status_code, 200, employee_login.content)
        self.assertEqual(employee_login.json()["user"]["email"], user.email)

        rotated_code = owner_client.post(
            "/api/auth/company-code/",
            data=json.dumps({}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=owner_csrf,
        )
        self.assertEqual(rotated_code.status_code, 200, rotated_code.content)
        self.assertEqual(
            owner_client.get("/api/auth/team-progress/").status_code, 200
        )
        self.assertEqual(
            owner_client.get("/api/auth/team-progress/").json()["employees"][0]["email"],
            "employee@example.com",
        )

    def test_employee_email_verification_rejects_wrong_code(self):
        from django.contrib.auth.hashers import make_password
        from datetime import timedelta

        organization = Organization.objects.create(
            name="Entreprise Code",
            enrollment_code_hash=make_password("entreprise-key"),
        )
        user = User.objects.create_user(
            username="pending@example.com",
            email="pending@example.com",
            password="Secure-Password-491!",
            is_active=False,
        )
        OrganizationMembership.objects.create(
            organization=organization,
            user=user,
            role=OrganizationMembership.Role.SALES,
            is_active=False,
        )
        EmailVerification.objects.create(
            user=user,
            code_hash=make_password("123456"),
            expires_at=timezone.now() + timedelta(minutes=15),
        )
        response = self._post(
            "/api/auth/verify-email/",
            {"email": user.email, "code": "000000"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.get(pk=user.pk).is_active)
        self.assertEqual(EmailVerification.objects.get(user=user).attempts, 1)

    def test_module_permissions_use_the_selected_company_membership(self):
        user = User.objects.create_user(
            username="multi-company@example.com",
            email="multi-company@example.com",
            password="Secure-Password-491!",
        )
        sales_company = Organization.objects.create(name="Société commerciale")
        accounting_company = Organization.objects.create(name="Société comptable")
        OrganizationMembership.objects.create(
            organization=sales_company,
            user=user,
            role=OrganizationMembership.Role.SALES,
        )
        OrganizationMembership.objects.create(
            organization=accounting_company,
            user=user,
            role=OrganizationMembership.Role.ACCOUNTANT,
        )
        _enable_mfa_for_user(user)
        self.client.force_login(user)
        denied = self.client.get("/api/accounting/accounts/")
        self.assertEqual(denied.status_code, 403)
        allowed = self.client.get(
            "/api/accounting/accounts/",
            HTTP_X_ORGANIZATION_ID=str(accounting_company.pk),
        )
        self.assertEqual(allowed.status_code, 200, allowed.content)

    def test_module_access_requires_director_approval(self):
        organization = Organization.objects.create(name="Société des modules")
        director = User.objects.create_user(
            username="director@example.com",
            email="director@example.com",
            password="Secure-Password-491!",
        )
        employee = User.objects.create_user(
            username="employee@example.com",
            email="employee@example.com",
            password="Secure-Password-491!",
        )
        OrganizationMembership.objects.create(
            organization=organization,
            user=director,
            role=OrganizationMembership.Role.DIRECTOR,
        )
        membership = OrganizationMembership.objects.create(
            organization=organization,
            user=employee,
            role=OrganizationMembership.Role.ACCOUNTANT,
        )
        UserProfile.objects.create(user=employee, service_domain="accounting")
        _enable_mfa_for_user(director)
        _enable_mfa_for_user(employee)

        self.client.force_login(employee)
        self.csrf_token = self._get_csrf_token()
        request = self._post(
            "/api/auth/module-access/",
            {"module": "clients", "reason": "Je dois consulter les dossiers clients."},
        )
        self.assertEqual(request.status_code, 201, request.content)
        self.assertEqual(
            self.client.get("/api/clients/").status_code,
            403,
        )
        director_client = DjangoClient(enforce_csrf_checks=True)
        director_client.force_login(director)
        director_csrf = director_client.get("/api/auth/csrf/").json()["csrfToken"]
        approval = director_client.post(
            f"/api/auth/module-access/{request.json()['id']}/decision/",
            data=json.dumps({"decision": "approve"}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=director_csrf,
        )
        self.assertEqual(approval.status_code, 200, approval.content)

        membership.refresh_from_db()
        self.assertIn("clients", membership.approved_modules)
        self.assertEqual(self.client.get("/api/clients/").status_code, 200)

    def test_small_business_owner_modules_follow_its_sector(self):
        user = User.objects.create_user(
            username="small-owner@example.com",
            email="small-owner@example.com",
            password="Secure-Password-491!",
        )
        commerce = Organization.objects.create(
            name="Commerce local",
            organization_type=Organization.OrganizationType.SMALL,
            sector=Organization.Sector.COMMERCE,
        )
        agriculture = Organization.objects.create(
            name="Ferme locale",
            organization_type=Organization.OrganizationType.SMALL,
            sector=Organization.Sector.AGRICULTURE,
        )
        commerce_member = OrganizationMembership.objects.create(
            organization=commerce,
            user=user,
            role=OrganizationMembership.Role.ADMIN,
        )
        agriculture_member = OrganizationMembership.objects.create(
            organization=agriculture,
            user=user,
            role=OrganizationMembership.Role.ADMIN,
        )

        commerce_modules = available_modules(commerce_member)
        agriculture_modules = available_modules(agriculture_member)
        self.assertIn("sales", commerce_modules)
        self.assertNotIn("production", commerce_modules)
        self.assertIn("production", agriculture_modules)
        self.assertNotIn("sales", agriculture_modules)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_mail_link_sets_a_new_password(self):
        user = User.objects.create_user(
            username="owner@example.com",
            email="owner@example.com",
            password="Original-Password-491!",
        )
        secret = generate_totp_secret()
        TwoFactorCredential.objects.create(
            user=user,
            encrypted_secret=encrypt_totp_secret(secret),
            is_enabled=True,
        )
        token_response = self.client.post(
            "/api/token/",
            data=json.dumps(
                {
                    "username": "owner@example.com",
                    "password": "Original-Password-491!",
                    "otp": _totp(secret, int(time.time() // 30)),
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(token_response.status_code, 200, token_response.content)
        refresh_token = token_response.json()["refresh"]
        response = self._post(
            "/api/auth/password-reset/",
            {"email": "owner@example.com"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

        link = re.search(r"https?://\S+", mail.outbox[0].body).group(0)
        parsed_link = urlparse(link)
        confirmation = re.fullmatch(
            r"/password-reset/([^/]+)/([^/]+)/?", parsed_link.path
        )
        self.assertIsNotNone(confirmation)
        uid, token = confirmation.groups()
        self.assertEqual(self.client.get(parsed_link.path).status_code, 200)
        csrf_token = self._get_csrf_token()
        result = self._post(
            "/api/auth/password-reset/confirm/",
            {"uid": uid, "token": token, "password": "New-Secure-Password-691!"},
            csrf_token,
        )

        self.assertEqual(result.status_code, 200, result.content)
        user.refresh_from_db()
        self.assertTrue(user.check_password("New-Secure-Password-691!"))
        revoked_refresh = self.client.post(
            "/api/token/refresh/",
            data=json.dumps({"refresh": refresh_token}),
            content_type="application/json",
        )
        self.assertEqual(revoked_refresh.status_code, 401)

    def test_client_api_only_returns_data_from_members_organization(self):
        user = User.objects.create_user(
            username="user@example.com",
            email="user@example.com",
            password="Secure-Password-491!",
        )
        own_org = Organization.objects.create(name="Société A")
        other_org = Organization.objects.create(name="Société B")
        OrganizationMembership.objects.create(
            organization=own_org,
            user=user,
            role=OrganizationMembership.Role.SALES,
        )
        Client.objects.create(
            organization=own_org,
            code_client="A-1",
            raison_sociale="Client visible",
        )
        Client.objects.create(
            organization=other_org,
            code_client="B-1",
            raison_sociale="Client privé",
        )
        _enable_mfa_for_user(user)
        self.client.force_login(user)

        response = self.client.get("/api/clients/")

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["raison_sociale"], "Client visible")


class FinanceAndMFATests(TestCase):
    def setUp(self):
        self.client = DjangoClient(enforce_csrf_checks=True)
        self.user = User.objects.create_user(
            username="finance@example.com",
            email="finance@example.com",
            password="Secure-Password-491!",
        )
        self.organization = Organization.objects.create(
            name="Société Finance", country_code="CI", tax_regime="standard"
        )
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=OrganizationMembership.Role.ADMIN,
        )
        _enable_mfa_for_user(self.user)
        self.client.force_login(self.user)
        self.csrf_token = self.client.get("/api/auth/csrf/").json()["csrfToken"]

    def create_verified_rules(self):
        from .models import JurisdictionRuleSet

        return JurisdictionRuleSet.objects.create(
            organization=self.organization,
            country_code="CI",
            tax_regime="standard",
            effective_from="2026-01-01",
            payroll_rules={
                "employee_contributions": [{"name": "Employee", "rate": "0.03"}],
                "employer_contributions": [{"name": "Employer", "rate": "0.10"}],
                "income_tax_brackets": [{"up_to": None, "rate": "0.05"}],
                "tax_free_allowance": "0",
            },
            tax_rules={"VAT": {"method": "percentage", "rate": "0.18"}},
            source_label="Barème de test",
            created_by=self.user,
            verified=True,
            verified_by=self.user,
        )

    def _post(self, path, payload, csrf_token=None):
        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf_token or self.csrf_token,
        )

    def test_accounting_entries_must_balance_before_posting_and_are_immutable(self):
        journal = AccountingJournal.objects.create(
            organization=self.organization, code="OD", name="Opérations diverses"
        )
        debit_account = AccountingAccount.objects.create(
            organization=self.organization, code="601", name="Achats", account_type="expense"
        )
        credit_account = AccountingAccount.objects.create(
            organization=self.organization, code="401", name="Fournisseurs", account_type="liability"
        )
        response = self._post(
            "/api/accounting/entries/",
            {
                "journal": journal.pk,
                "reference": "OD-2026-001",
                "description": "Facture fournisseur",
                "entry_date": "2026-11-15",
                "lines": [
                    {"account": debit_account.pk, "debit": "100.00", "credit": "0.00"},
                    {"account": credit_account.pk, "debit": "0.00", "credit": "100.00"},
                ],
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        entry_id = response.json()["id"]
        response = self._post(f"/api/accounting/entries/{entry_id}/post/", {})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "posted")
        trial_balance = self.client.get("/api/accounting/trial-balance/")
        self.assertEqual(trial_balance.status_code, 200, trial_balance.content)
        self.assertTrue(trial_balance.json()["is_balanced"])
        self.assertEqual(trial_balance.json()["total_debit"], "100.00")
        self.assertEqual(trial_balance.json()["total_credit"], "100.00")
        self.assertEqual(
            self.client.patch(
                f"/api/accounting/entries/{entry_id}/",
                data=json.dumps({"description": "Modification interdite"}),
                content_type="application/json",
                HTTP_X_CSRFTOKEN=self.csrf_token,
            ).status_code,
            405,
        )
        reversal = self._post(f"/api/accounting/entries/{entry_id}/reverse/", {})
        self.assertEqual(reversal.status_code, 201, reversal.content)
        self.assertEqual(reversal.json()["reversal_of"], entry_id)
        self.assertEqual(
            reversal.json()["total_debit"], response.json()["total_credit"]
        )

    def test_payroll_computes_net_pay_and_requires_state_transitions(self):
        self.create_verified_rules()
        employee = Employe.objects.create(
            organization=self.organization,
            matricule="EMP-001",
            nom="Diallo",
            prenom="Awa",
            salaire_base="300000",
            is_active=True,
        )
        response = self._post(
            "/api/payroll/runs/",
            {
                "period_start": "2026-11-01",
                "period_end": "2026-11-30",
                "payslips": [
                    {
                        "employee": employee.pk,
                        "bonuses": "20000",
                        "overtime_amount": "10000",
                        "other_deductions": "5000",
                    }
                ],
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        run = PayrollRun.objects.get(pk=response.json()["id"])
        self.assertEqual(response.json()["slips"][0]["gross_pay"], "330000.00")
        self.assertEqual(response.json()["slips"][0]["income_tax"], "16500.00")
        self.assertEqual(response.json()["slips"][0]["social_contributions"], "9900.00")
        self.assertEqual(response.json()["slips"][0]["net_pay"], "298600.00")
        approved = self._post(f"/api/payroll/runs/{run.pk}/approve/", {})
        self.assertEqual(approved.status_code, 200, approved.content)
        paid = self._post(f"/api/payroll/runs/{run.pk}/mark_paid/", {})
        self.assertEqual(paid.status_code, 200, paid.content)
        self.assertEqual(paid.json()["status"], "paid")

    def test_tax_declaration_requires_filing_before_payment(self):
        self.create_verified_rules()
        response = self._post(
            "/api/tax/declarations/",
            {
                "tax_type": "VAT",
                "period_start": "2026-10-01",
                "period_end": "2026-10-31",
                "due_date": "2026-11-20",
                "taxable_base": "100000",
                "recoverable_tax": "0",
                "notes": "Déclaration préparée selon le régime configuré.",
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        declaration_id = response.json()["id"]
        payment = self._post(f"/api/tax/declarations/{declaration_id}/mark_paid/", {})
        self.assertEqual(payment.status_code, 400)
        unconfirmed = self._post(f"/api/tax/declarations/{declaration_id}/file/", {})
        self.assertEqual(unconfirmed.status_code, 400)
        filed = self._post(
            f"/api/tax/declarations/{declaration_id}/file/",
            {
                "external_reference": "PORTAIL-2026-001",
                "confirm_external_filing": True,
            },
        )
        self.assertEqual(filed.status_code, 200, filed.content)
        self.assertEqual(filed.json()["reference"], "PORTAIL-2026-001")
        paid = self._post(f"/api/tax/declarations/{declaration_id}/mark_paid/", {})
        self.assertEqual(paid.status_code, 200, paid.content)
        self.assertEqual(paid.json()["status"], TaxDeclaration.Status.PAID)

    def test_tax_declaration_requires_a_verified_applicable_rule_set(self):
        response = self._post(
            "/api/tax/declarations/",
            {
                "tax_type": "VAT",
                "period_start": "2026-10-01",
                "period_end": "2026-10-31",
                "due_date": "2026-11-20",
                "taxable_base": "100000",
            },
        )
        self.assertEqual(response.status_code, 400, response.content)

    def test_payroll_rejects_an_unconfigured_jurisdiction(self):
        employee = Employe.objects.create(
            organization=self.organization,
            matricule="EMP-002",
            nom="Traore",
            prenom="Mariam",
            salaire_base="300000",
            is_active=True,
        )
        response = self._post(
            "/api/payroll/runs/",
            {
                "period_start": "2026-11-01",
                "period_end": "2026-11-30",
                "payslips": [{"employee": employee.pk}],
            },
        )
        self.assertEqual(response.status_code, 400, response.content)

    def test_payroll_calculates_progressive_tax_and_capped_contributions(self):
        result = calculate_payroll(
            1000,
            {
                "employee_contributions": [
                    {"name": "Capped", "rate": "0.10", "cap": "600"}
                ],
                "employer_contributions": [],
                "income_tax_brackets": [
                    {"up_to": "500", "rate": "0.10"},
                    {"up_to": None, "rate": "0.20"},
                ],
                "tax_free_allowance": "0",
            },
        )
        self.assertEqual(result["income_tax"], 150)
        self.assertEqual(result["employee_contributions"], 60)

    def test_rule_sets_are_verified_explicitly_and_then_immutable(self):
        payload = {
            "country_code": "CI",
            "tax_regime": "standard",
            "effective_from": "2026-01-01",
            "effective_to": None,
            "payroll_rules": {
                "employee_contributions": [],
                "employer_contributions": [],
                "income_tax_brackets": [{"up_to": None, "rate": "0"}],
                "tax_free_allowance": "0",
            },
            "tax_rules": {"VAT": {"method": "percentage", "rate": "0.18"}},
            "source_label": "Référence officielle à confirmer",
        }
        response = self._post("/api/legal/rule-sets/", payload)
        self.assertEqual(response.status_code, 201, response.content)
        rule_set_id = response.json()["id"]
        self.assertFalse(response.json()["verified"])

        verified = self._post(f"/api/legal/rule-sets/{rule_set_id}/verify/", {})
        self.assertEqual(verified.status_code, 200, verified.content)
        self.assertTrue(verified.json()["verified"])

        updated = self.client.patch(
            f"/api/legal/rule-sets/{rule_set_id}/",
            data=json.dumps({"source_label": "Modification"}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(updated.status_code, 400, updated.content)
        deleted = self.client.delete(
            f"/api/legal/rule-sets/{rule_set_id}/",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(deleted.status_code, 400, deleted.content)

    def test_purchase_receipt_updates_stock_once_and_records_movement(self):
        supplier = Supplier.objects.create(
            organization=self.organization, code="FOU-1", name="Fournisseur"
        )
        product = Produit.objects.create(
            organization=self.organization,
            code="PRD-1",
            designation="Matière première",
            stock_actuel="5",
        )
        response = self._post(
            "/api/purchase-orders/",
            {
                "supplier": supplier.pk,
                "reference": "ACH-2026-001",
                "expected_at": "2026-11-20",
                "lines": [{"product": product.pk, "quantity": "10", "unit_cost": "125.00"}],
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        order_id = response.json()["id"]
        self.assertEqual(self._post(f"/api/purchase-orders/{order_id}/submit/", {}).status_code, 200)
        self.assertEqual(self._post(f"/api/purchase-orders/{order_id}/approve/", {}).status_code, 200)
        received = self._post(f"/api/purchase-orders/{order_id}/receive/", {})
        self.assertEqual(received.status_code, 200, received.content)
        product.refresh_from_db()
        self.assertEqual(str(product.stock_actuel), "15.000")
        self.assertEqual(
            StockMovement.objects.filter(reference="ACH-2026-001").count(), 1
        )
        duplicate_receipt = self._post(f"/api/purchase-orders/{order_id}/receive/", {})
        self.assertEqual(duplicate_receipt.status_code, 400)

    def test_maintenance_work_order_tracks_equipment_and_cost(self):
        equipment = Equipment.objects.create(
            organization=self.organization, code="EQ-001", name="Groupe électrogène"
        )
        response = self._post(
            "/api/maintenance/work-orders/",
            {
                "equipment": equipment.pk,
                "work_type": "preventive",
                "title": "Entretien périodique",
                "scheduled_at": "2026-11-16T09:00:00Z",
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        work_order_id = response.json()["id"]
        started = self._post(
            f"/api/maintenance/work-orders/{work_order_id}/start/", {}
        )
        self.assertEqual(started.status_code, 200, started.content)
        equipment.refresh_from_db()
        self.assertEqual(equipment.status, Equipment.Status.MAINTENANCE)
        completed = self._post(
            f"/api/maintenance/work-orders/{work_order_id}/complete/",
            {"cost": "25000"},
        )
        self.assertEqual(completed.status_code, 200, completed.content)
        self.assertEqual(completed.json()["cost"], "25000.00")
        equipment.refresh_from_db()
        self.assertEqual(equipment.status, Equipment.Status.ACTIVE)

    def test_production_consumes_material_and_adds_finished_goods_once(self):
        finished = Produit.objects.create(
            organization=self.organization, code="FG-1", designation="Produit fini"
        )
        material = Produit.objects.create(
            organization=self.organization,
            code="RM-1",
            designation="Matière première",
            stock_actuel="10",
        )
        response = self._post(
            "/api/production/boms/",
            {
                "code": "BOM-1",
                "name": "Nomenclature produit fini",
                "product": finished.pk,
                "lines": [{"component": material.pk, "quantity": "2.000"}],
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        order = self._post(
            "/api/production/orders/",
            {
                "bill_of_materials": response.json()["id"],
                "reference": "OF-2026-001",
                "quantity": "3.000",
            },
        )
        self.assertEqual(order.status_code, 201, order.content)
        order_id = order.json()["id"]
        started = self._post(f"/api/production/orders/{order_id}/start/", {})
        self.assertEqual(started.status_code, 200, started.content)
        material.refresh_from_db()
        self.assertEqual(str(material.stock_actuel), "4.000")
        completed = self._post(f"/api/production/orders/{order_id}/complete/", {})
        self.assertEqual(completed.status_code, 200, completed.content)
        finished.refresh_from_db()
        self.assertEqual(str(finished.stock_actuel), "3.000")
        self.assertEqual(
            StockMovement.objects.filter(reference="OF-2026-001").count(), 2
        )
        duplicate = self._post(f"/api/production/orders/{order_id}/complete/", {})
        self.assertEqual(duplicate.status_code, 400)

    def test_production_refuses_insufficient_material_without_partial_stock_change(self):
        finished = Produit.objects.create(
            organization=self.organization, code="FG-2", designation="Produit fini"
        )
        material = Produit.objects.create(
            organization=self.organization,
            code="RM-2",
            designation="Matière",
            stock_actuel="1",
        )
        bom = BillOfMaterials.objects.create(
            organization=self.organization, product=finished, code="BOM-2", name="BOM test"
        )
        from .models import BillOfMaterialsLine

        BillOfMaterialsLine.objects.create(
            bill_of_materials=bom, component=material, quantity="2"
        )
        order = ProductionOrder.objects.create(
            organization=self.organization,
            bill_of_materials=bom,
            reference="OF-2026-002",
            quantity="1",
            component_snapshot=[
                {"product_id": material.pk, "code": material.code, "name": material.designation,
                 "quantity_per_unit": "2.000"}
            ],
            created_by=self.user,
        )
        response = self._post(f"/api/production/orders/{order.pk}/start/", {})
        self.assertEqual(response.status_code, 400, response.content)
        material.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(str(material.stock_actuel), "1.000")
        self.assertEqual(order.status, ProductionOrder.Status.PLANNED)
        self.assertFalse(StockMovement.objects.filter(reference=order.reference).exists())

    def test_recruitment_offer_hiring_creates_employee_in_same_organization(self):
        application = RecruitmentApplication.objects.create(
            organization=self.organization,
            position="Comptable",
            first_name="Awa",
            last_name="Diallo",
            email="awa@example.com",
            status=RecruitmentApplication.Status.OFFERED,
        )
        response = self._post(
            f"/api/recruitment/applications/{application.pk}/hire/",
            {"matricule": "EMP-RECR-1"},
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], RecruitmentApplication.Status.HIRED)
        self.assertEqual(response.json()["employee_id"], Employe.objects.get(
            organization=self.organization, matricule="EMP-RECR-1"
        ).pk)

    def test_tender_lifecycle_records_bids_and_award(self):
        supplier = Supplier.objects.create(
            organization=self.organization, code="TENDER-SUP", name="Offre Exemple"
        )
        response = self._post(
            "/api/tenders/",
            {
                "reference": "AO-2026-01",
                "title": "Fourniture de matériel",
                "description": "Exigences techniques",
                "closes_at": (timezone.now() + timedelta(days=2)).isoformat(),
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        tender_id = response.json()["id"]
        published = self._post(f"/api/tenders/{tender_id}/publish/", {})
        self.assertEqual(published.status_code, 200, published.content)
        bid = self._post(
            "/api/tender-bids/",
            {
                "tender": tender_id,
                "supplier": supplier.pk,
                "amount": "1250.00",
                "proposal": "Livraison sous trente jours",
            },
        )
        self.assertEqual(bid.status_code, 201, bid.content)
        self.assertEqual(bid.json()["currency"], self.organization.default_currency)
        closed = self._post(f"/api/tenders/{tender_id}/close/", {})
        self.assertEqual(closed.status_code, 200, closed.content)
        awarded = self._post(
            f"/api/tenders/{tender_id}/award/", {"bid": bid.json()["id"]}
        )
        self.assertEqual(awarded.status_code, 200, awarded.content)
        self.assertEqual(awarded.json()["status"], ProcurementTender.Status.AWARDED)
        self.assertEqual(awarded.json()["awarded_bid"], bid.json()["id"])

    def test_csv_import_is_atomic_and_exports_formula_safe_values(self):
        existing = Client.objects.create(
            organization=self.organization,
            code_client="CLI-EXIST",
            raison_sociale="Client existant",
        )
        invalid_csv = (
            "code_client,raison_sociale,telephone,email,adresse\n"
            "CLI-NEW,Nouveau client,,,Adresse\n"
            "CLI-EXIST,Dupliqué,,,Adresse\n"
        )
        response = self.client.post(
            "/api/data/clients/import/",
            {"file": SimpleUploadedFile("clients.csv", invalid_csv.encode())},
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(response.status_code, 400, response.content)
        self.assertFalse(
            Client.objects.filter(organization=self.organization, code_client="CLI-NEW").exists()
        )

        valid_csv = (
            "code_client,raison_sociale,telephone,email,adresse\n"
            'CLI-NEW,"=HYPERLINK(""https://example.test"")",,,Adresse\n'
        )
        response = self.client.post(
            "/api/data/clients/import/",
            {"file": SimpleUploadedFile("clients.csv", valid_csv.encode())},
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["imported"], 1)
        export = self.client.get("/api/data/clients/export/")
        self.assertEqual(export.status_code, 200)
        self.assertIn(b"'=HYPERLINK", export.content)
        self.assertIn(existing.code_client.encode(), export.content)
        template = self.client.get("/api/data/clients/template/")
        self.assertEqual(template.status_code, 200)
        self.assertIn(b"code_client,raison_sociale", template.content)

    def test_bank_account_stores_and_returns_only_last_four_digits(self):
        response = self._post(
            "/api/bank/accounts/",
            {
                "name": "Compte courant",
                "bank_name": "Banque Exemple",
                "account_number": "CI1234567890123456",
                "currency": "XOF",
                "opening_balance": "0.00",
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["account_last4"], "3456")
        self.assertNotIn("account_number", response.json())
        account = BankAccount.objects.get(pk=response.json()["id"])
        self.assertEqual(account.account_last4, "3456")
        self.assertFalse(hasattr(account, "account_number"))

    def test_bank_statement_import_reconciles_matching_posted_accounting_entry(self):
        journal = AccountingJournal.objects.create(
            organization=self.organization, code="BQ", name="Banque"
        )
        bank_accounting = AccountingAccount.objects.create(
            organization=self.organization,
            code="512",
            name="Banque",
            account_type="asset",
        )
        counterpart = AccountingAccount.objects.create(
            organization=self.organization,
            code="411",
            name="Client",
            account_type="asset",
        )
        bank_account = BankAccount.objects.create(
            organization=self.organization,
            name="Compte courant",
            currency="XOF",
            accounting_account=bank_accounting,
        )
        entry_date = timezone.localdate()
        entry = AccountingTransaction.objects.create(
            organization=self.organization,
            journal=journal,
            reference="BQ-2026-01",
            description="Encaissement client",
            entry_date=entry_date,
            status=AccountingTransaction.Status.POSTED,
            created_by=self.user,
            posted_by=self.user,
            posted_at=timezone.now(),
        )
        AccountingLine.objects.create(
            transaction=entry, account=bank_accounting, debit="500.00", credit="0"
        )
        AccountingLine.objects.create(
            transaction=entry, account=counterpart, debit="0", credit="500.00"
        )
        csv_content = (
            "date,reference,description,debit,credit\n"
            f"{entry_date.isoformat()},R-001,Encaissement,500.00,0\n"
        )
        imported = self.client.post(
            "/api/bank/statement-import/",
            {
                "account": str(bank_account.pk),
                "file": SimpleUploadedFile("releve.csv", csv_content.encode()),
            },
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(imported.status_code, 201, imported.content)
        line = BankStatementLine.objects.get(account=bank_account)
        reconciled = self._post(
            f"/api/bank/statement-lines/{line.pk}/reconcile/",
            {"accounting_transaction": entry.pk},
        )
        self.assertEqual(reconciled.status_code, 200, reconciled.content)
        line.refresh_from_db()
        self.assertEqual(line.accounting_transaction_id, entry.pk)

    def test_document_upload_validates_type_and_download_is_organization_scoped(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            upload = self.client.post(
                "/api/documents/",
                {
                    "title": "Contrat fournisseur",
                    "category": "contrat",
                    "file": SimpleUploadedFile("contrat.pdf", b"%PDF-1.7\nDocument test"),
                },
                HTTP_X_CSRFTOKEN=self.csrf_token,
            )
            self.assertEqual(upload.status_code, 201, upload.content)
            document = OrganizationDocument.objects.get(pk=upload.json()["id"])
            self.assertEqual(len(document.sha256), 64)
            download = self.client.get(upload.json()["download_url"])
            self.assertEqual(download.status_code, 200)
            self.assertEqual(b"".join(download.streaming_content), b"%PDF-1.7\nDocument test")
            self.assertTrue(
                ActivityLog.objects.filter(
                    organization=self.organization,
                    actor=self.user,
                    action="organization_document_download",
                    object_id=str(document.pk),
                ).exists()
            )

            rejected = self.client.post(
                "/api/documents/",
                {
                    "title": "Fichier falsifié",
                    "file": SimpleUploadedFile("faux.pdf", b"not a pdf"),
                },
                HTTP_X_CSRFTOKEN=self.csrf_token,
            )
            self.assertEqual(rejected.status_code, 400)
            self.assertEqual(OrganizationDocument.objects.count(), 1)

    def test_reporting_is_organization_scoped_and_exports_csv(self):
        CommandeVente.objects.create(
            organization=self.organization,
            numero="CMD-REPORT-1",
            montant="2500",
            status="paid",
        )
        other_org = Organization.objects.create(name="Autre entreprise")
        CommandeVente.objects.create(
            organization=other_org,
            numero="CMD-REPORT-2",
            montant="9999",
            status="paid",
        )
        report = self.client.get("/api/reporting/summary/")
        self.assertEqual(report.status_code, 200, report.content)
        self.assertEqual(report.json()["metrics"]["confirmed_revenue"], "2500.00")
        csv_response = self.client.get("/api/reporting/summary/?export=csv")
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn("text/csv", csv_response["Content-Type"])
        self.assertIn(b"2500.00", csv_response.content)

    def test_reporting_trends_are_monthly_scoped_and_export_csv(self):
        order = CommandeVente.objects.create(
            organization=self.organization,
            numero="CMD-TREND-1",
            montant="1200",
            status="paid",
        )
        CommandeVente.objects.filter(pk=order.pk).update(
            date_creation=datetime(
                2026, 1, 15, tzinfo=timezone.get_current_timezone()
            )
        )
        other_org = Organization.objects.create(name="Autre entreprise")
        other_order = CommandeVente.objects.create(
            organization=other_org,
            numero="CMD-TREND-2",
            montant="99999",
            status="paid",
        )
        CommandeVente.objects.filter(pk=other_order.pk).update(
            date_creation=datetime(
                2026, 1, 20, tzinfo=timezone.get_current_timezone()
            )
        )

        response = self.client.get(
            "/api/reporting/trends/?start_date=2026-01-01&end_date=2026-02-28"
        )
        self.assertEqual(response.status_code, 200, response.content)
        trends = response.json()["trends"]
        self.assertEqual([row["month"] for row in trends], ["2026-01", "2026-02"])
        self.assertEqual(trends[0]["confirmed_revenue"], "1200.00")
        self.assertEqual(trends[0]["approved_purchase_value"], "0.00")
        self.assertEqual(trends[1]["confirmed_revenue"], "0.00")

        csv_response = self.client.get(
            "/api/reporting/trends/?start_date=2026-01-01&end_date=2026-02-28&export=csv"
        )
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn("text/csv", csv_response["Content-Type"])
        self.assertIn(b"1200.00", csv_response.content)
        self.assertNotIn(b"99999", csv_response.content)

    def test_reporting_trends_reject_invalid_or_oversized_periods(self):
        reversed_period = self.client.get(
            "/api/reporting/trends/?start_date=2026-02-01&end_date=2026-01-01"
        )
        self.assertEqual(reversed_period.status_code, 400)
        oversized_period = self.client.get(
            "/api/reporting/trends/?start_date=2020-01-01&end_date=2026-01-01"
        )
        self.assertEqual(oversized_period.status_code, 400)
        invalid_forecast = self.client.get(
            "/api/reporting/trends/?forecast_months=13"
        )
        self.assertEqual(invalid_forecast.status_code, 400)

    def test_reporting_forecast_projects_monthly_metrics_from_history(self):
        for month, amount in ((1, "100"), (2, "200"), (3, "300")):
            order = CommandeVente.objects.create(
                organization=self.organization,
                numero=f"CMD-FORECAST-{month}",
                montant=amount,
                status="paid",
            )
            CommandeVente.objects.filter(pk=order.pk).update(
                date_creation=datetime(
                    2026, month, 15, tzinfo=timezone.get_current_timezone()
                )
            )

        response = self.client.get(
            "/api/reporting/trends/?start_date=2026-01-01"
            "&end_date=2026-03-31&forecast_months=2"
        )
        self.assertEqual(response.status_code, 200, response.content)
        forecast = response.json()["forecast"]
        self.assertTrue(forecast["available"])
        self.assertEqual(forecast["method"], "linear_least_squares")
        self.assertEqual(
            [row["month"] for row in forecast["series"]],
            ["2026-04", "2026-05"],
        )
        self.assertEqual(
            [row["confirmed_revenue"] for row in forecast["series"]],
            ["400.00", "500.00"],
        )

    def test_mfa_is_disabled_for_session_and_token_login(self):
        self.client.logout()
        self.user.two_factor.delete()
        TwoFactorCredential.objects.create(
            user=self.user,
            encrypted_secret=encrypt_totp_secret(generate_totp_secret()),
            is_enabled=True,
        )
        self.csrf_token = self.client.get("/api/auth/csrf/").json()["csrfToken"]
        login_response = self._post(
            "/api/auth/login/",
            {"email": self.user.email, "password": "Secure-Password-491!"},
        )
        self.assertEqual(login_response.status_code, 200, login_response.content)
        self.assertEqual(
            login_response.json()["user"]["memberships"][0]["role"],
            "admin",
        )
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

        token_login = self.client.post(
            "/api/token/",
            data=json.dumps(
                {"username": self.user.email, "password": "Secure-Password-491!"}
            ),
            content_type="application/json",
        )
        self.assertEqual(token_login.status_code, 200, token_login.content)
        status_response = self.client.get("/api/auth/mfa/status/")
        self.assertEqual(status_response.status_code, 200)
        self.assertFalse(status_response.json()["enabled"])
        self.assertFalse(status_response.json()["available"])

    def test_recovery_codes_are_one_time_and_stored_as_digests(self):
        self.user.two_factor.delete()
        codes, digests = create_recovery_codes()
        credential = TwoFactorCredential.objects.create(
            user=self.user,
            encrypted_secret=encrypt_totp_secret(generate_totp_secret()),
            recovery_code_hashes=digests,
            is_enabled=True,
        )
        self.assertNotIn(codes[0], str(digests))
        self.assertTrue(verify_and_consume_recovery_code(credential, codes[0]))
        self.assertFalse(verify_and_consume_recovery_code(credential, codes[0]))

    def test_two_factor_setup_is_unavailable(self):
        self.user.two_factor.delete()
        setup = self._post("/api/auth/mfa/setup/", {})
        self.assertEqual(setup.status_code, 410, setup.content)
        self.assertFalse(TwoFactorCredential.objects.filter(user=self.user).exists())

    def test_authenticated_api_csrf_error_uses_json_rest_framework_format(self):
        response = self._post("/api/auth/mfa/setup/", {}, csrf_token="stale-token")

        self.assertEqual(response.status_code, 403)
        self.assertTrue(response.json()["detail"].startswith("CSRF Failed:"))
