import csv
import io
import json
import logging
import secrets
import smtplib
import time
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import (
    authenticate, get_user_model, login, logout,
)
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.mail import send_mail
from django.core.validators import EmailValidator
from django.db import transaction
from django.db.utils import IntegrityError
from django.db.models import Count, F, Max, Q, Sum
from django.db.models.functions import TruncMonth
from django.conf import settings
from django.contrib.auth import update_session_auth_hash
from django.core.exceptions import ValidationError
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from django.utils.http import urlsafe_base64_decode
from django.contrib.auth.tokens import default_token_generator
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import (
    AccountingAccount,
    AccountingLine,
    AccountingTransaction,
    ActivityLog,
    BankAccount,
    BankStatementLine,
    Client,
    CommandeVente,
    EmailVerification,
    Employe,
    Notification,
    Organization,
    OrganizationDocument,
    OrganizationMembership,
    ModuleAccessRequest,
    PayrollRun,
    Payslip,
    Produit,
    ProcurementTender,
    PurchaseOrder,
    PurchaseOrderLine,
    Supplier,
    Task,
    TwoFactorCredential,
    UserProfile,
)
from .country_codes import ISO_3166_1_ALPHA_2
from .serializers import (
    ClientSerializer,
    ProductSerializer,
    ProfileSerializer,
    RegistrationSerializer,
    EmployeeRegistrationSerializer,
    SERVICE_DOMAIN_ROLES,
    SmallBusinessRegistrationSerializer,
)
from .security_services import (
    decrypt_totp_secret,
    encrypt_totp_secret,
    create_recovery_codes,
    generate_totp_secret,
    matching_counter,
    provisioning_uri,
    verify_and_consume_two_factor_code,
)
from .module_access import (
    DOMAIN_MODULES,
    MODULES,
    active_membership,
    available_modules,
    module_for_path,
)
from .permissions import IsAuthenticated
from .services import DashboardService

User = get_user_model()
logger = logging.getLogger(__name__)
AUTH_LIMIT = 8
AUTH_WINDOW_SECONDS = 15 * 60
EMAIL_VERIFICATION_TTL = timedelta(minutes=15)
EMAIL_VERIFICATION_MAX_ATTEMPTS = 5


class _EmailDeliveryFailed(Exception):
    pass


def _role_denied(request, allowed_roles):
    membership = active_membership(request)
    explicitly_approved = (
        membership
        and module_for_path(request.path) in (membership.approved_modules or [])
        and request.method != "DELETE"
    )
    if membership is None or (
        membership.role not in allowed_roles and not explicitly_approved
    ):
        return Response(
            {"detail": "Votre rôle ne permet pas l’accès à cette fonctionnalité."},
            status=status.HTTP_403_FORBIDDEN,
        )
    return None


class MFAAwareTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        result = super().validate(attrs)
        if not settings.MFA_ENABLED:
            return result
        try:
            credential = self.user.two_factor
        except TwoFactorCredential.DoesNotExist:
            raise AuthenticationFailed(
                "Activez la double authentification depuis la connexion web."
            )
        if not credential.is_enabled:
            raise AuthenticationFailed(
                "Activez la double authentification depuis la connexion web."
            )
        if credential.is_enabled and not verify_and_consume_two_factor_code(
            credential, self.initial_data.get("otp")
        ):
            raise AuthenticationFailed("Code d’authentification à deux facteurs invalide.")
        return result


class RateLimitedTokenObtainPairView(TokenObtainPairView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"
    serializer_class = MFAAwareTokenObtainPairSerializer


class RateLimitedTokenRefreshView(TokenRefreshView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth-refresh"


def _client_ip(request):
    return request.META.get("REMOTE_ADDR", "unknown")


def _is_rate_limited(request, action):
    key = f"auth:{action}:{_client_ip(request)}"
    if cache.add(key, 1, AUTH_WINDOW_SECONDS):
        return False
    try:
        return cache.incr(key) > AUTH_LIMIT
    except ValueError:
        return not cache.add(key, 1, AUTH_WINDOW_SECONDS)


def _revoke_user_tokens(user):
    from rest_framework_simplejwt.token_blacklist.models import (
        BlacklistedToken,
        OutstandingToken,
    )

    for token in OutstandingToken.objects.filter(user=user).iterator():
        BlacklistedToken.objects.get_or_create(token=token)


@require_GET
@ensure_csrf_cookie
def csrf_token(request):
    return JsonResponse({"csrfToken": get_token(request)})


@require_GET
def iso_countries(request):
    response = JsonResponse({"countries": sorted(ISO_3166_1_ALPHA_2)})
    response["Cache-Control"] = "public, max-age=86400"
    return response


@require_POST
@csrf_protect
def register(request):
    if _is_rate_limited(request, "register"):
        return JsonResponse(
            {"detail": "Trop de tentatives. Réessayez plus tard."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"detail": "Un objet JSON est attendu."}, status=400)

    serializer = RegistrationSerializer(data=payload)
    if not serializer.is_valid():
        return JsonResponse(serializer.errors, status=400)

    values = serializer.validated_data
    enrollment_code = secrets.token_urlsafe(12)
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                username=values["email"],
                email=values["email"],
                password=values["password"],
                first_name=values["first_name"],
                last_name=values["last_name"],
            )
            organization = Organization.objects.create(
                name=values["organization_name"],
                organization_type=Organization.OrganizationType.FULL,
                legal_name=values.get("organization_legal_name", ""),
                email=values.get("organization_email", ""),
                phone=values.get("organization_phone", ""),
                address=values.get("organization_address", ""),
                tax_id=values.get("organization_tax_id", ""),
                country_code=values["organization_country_code"],
                tax_regime=values["organization_tax_regime"],
                default_currency=values["default_currency"],
                default_language=values["preferred_language"],
                enrollment_code_hash=make_password(enrollment_code),
            )
            UserProfile.objects.create(
                user=user,
                phone=values.get("phone", ""),
                job_title=values.get("job_title", ""),
                preferred_language=values["preferred_language"],
            )
            OrganizationMembership.objects.create(
                organization=organization,
                user=user,
                role=OrganizationMembership.Role.ADMIN,
            )
            ActivityLog.objects.create(
                organization=organization,
                actor=user,
                action="register",
                object_type="auth.User",
                object_id=str(user.pk),
                summary="Création du compte administrateur de la société",
                ip_address=_client_ip(request),
            )
    except IntegrityError:
        return JsonResponse(
            {"detail": "Cette adresse e-mail est déjà associée à un compte."},
            status=status.HTTP_409_CONFLICT,
        )
    login(request, user)

    response = JsonResponse(
        {
            "user": {
                "id": user.pk,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
            },
            "organization": {"id": organization.pk, "name": organization.name},
            "enrollment_code": enrollment_code,
        },
        status=status.HTTP_201_CREATED,
    )
    response["Cache-Control"] = "private, no-store"
    return response


@require_POST
@csrf_protect
def register_small_business(request):
    if _is_rate_limited(request, "register"):
        return JsonResponse(
            {"detail": "Trop de tentatives. Réessayez plus tard."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"detail": "Un objet JSON est attendu."}, status=400)

    serializer = SmallBusinessRegistrationSerializer(data=payload)
    if not serializer.is_valid():
        return JsonResponse(serializer.errors, status=400)

    values = serializer.validated_data
    enrollment_code = secrets.token_urlsafe(12)
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                username=values["email"],
                email=values["email"],
                password=values["password"],
                first_name=values["first_name"],
                last_name=values["last_name"],
            )
            organization = Organization.objects.create(
                name=values["organization_name"],
                organization_type=Organization.OrganizationType.SMALL,
                sector=values["sector"],
                address=values["address"],
                phone=values["phone"],
                email=values["email"],
                enrollment_code_hash=make_password(enrollment_code),
            )
            UserProfile.objects.create(
                user=user,
                phone=values["phone"],
                address=values["address"],
            )
            OrganizationMembership.objects.create(
                organization=organization,
                user=user,
                role=OrganizationMembership.Role.ADMIN,
            )
            ActivityLog.objects.create(
                organization=organization,
                actor=user,
                action="register",
                object_type="auth.User",
                object_id=str(user.pk),
                summary="Création du compte administrateur de la petite entreprise",
                ip_address=_client_ip(request),
            )
    except IntegrityError:
        return JsonResponse(
            {"detail": "Cette adresse e-mail est déjà associée à un compte."},
            status=status.HTTP_409_CONFLICT,
        )
    login(request, user)
    response = JsonResponse(
        {
            "user": {
                "id": user.pk,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
            },
            "organization": {
                "id": organization.pk,
                "name": organization.name,
                "organization_type": organization.organization_type,
                "sector": organization.sector,
            },
            "enrollment_code": enrollment_code,
        },
        status=status.HTTP_201_CREATED,
    )
    response["Cache-Control"] = "private, no-store"
    return response


@require_POST
@csrf_protect
def register_employee(request):
    if _is_rate_limited(request, "employee-register"):
        return JsonResponse(
            {"detail": "Trop de tentatives. Réessayez plus tard."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"detail": "Un objet JSON est attendu."}, status=400)

    email = payload.get("email")
    if isinstance(email, str):
        expired_verification = EmailVerification.objects.filter(
            user__email__iexact=email.strip().lower(),
            user__is_active=False,
            expires_at__lte=timezone.now(),
        ).select_related("user").first()
        if expired_verification is not None:
            expired_verification.user.delete()

    serializer = EmployeeRegistrationSerializer(data=payload)
    if not serializer.is_valid():
        return JsonResponse(serializer.errors, status=400)

    values = serializer.validated_data
    organizations = Organization.objects.filter(
        name__iexact=values["organization_name"],
    ).exclude(enrollment_code_hash="")
    organization = next(
        (
            candidate
            for candidate in organizations
            if check_password(values["company_code"], candidate.enrollment_code_hash)
        ),
        None,
    )
    if organization is None:
        return JsonResponse(
            {"company_code": ["Le nom de la société ou son mot clé est invalide."]},
            status=400,
        )

    email_code = f"{secrets.randbelow(1_000_000):06d}"
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                username=values["email"],
                email=values["email"],
                password=values["password"],
                first_name=values["first_name"],
                last_name=values["last_name"],
                is_active=False,
            )
            profile = UserProfile.objects.create(
                user=user,
                phone=values["phone"],
                address=values["address"],
                job_title=values["job_title"],
                service_domain=values["service_domain"],
                preferred_language=values["preferred_language"],
            )
            membership = OrganizationMembership.objects.create(
                organization=organization,
                user=user,
                role=SERVICE_DOMAIN_ROLES[values["service_domain"]],
                is_active=False,
            )
            EmailVerification.objects.create(
                user=user,
                code_hash=make_password(email_code),
                expires_at=timezone.now() + EMAIL_VERIFICATION_TTL,
            )
            sent = send_mail(
                "Validation de votre compte GMEP GS",
                (
                    f"Bonjour {user.first_name},\n\n"
                    f"Votre code de validation GMEP GS est : {email_code}\n"
                    "Il expire dans 15 minutes. Si vous n’êtes pas à l’origine "
                    "de cette demande, ignorez cet e-mail."
                ),
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=False,
            )
            if sent != 1:
                raise _EmailDeliveryFailed
    except (
        IntegrityError,
        _EmailDeliveryFailed,
        OSError,
        RuntimeError,
        smtplib.SMTPException,
    ) as error:
        if isinstance(error, IntegrityError):
            return JsonResponse(
                {"detail": "Cette adresse e-mail est déjà associée à un compte."},
                status=status.HTTP_409_CONFLICT,
            )
        logger.exception("L’envoi du code de validation par e-mail a échoué.")
        return JsonResponse(
            {"detail": "L’e-mail de validation n’a pas pu être envoyé. Réessayez plus tard."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return JsonResponse(
        {
            "detail": "Un code de validation a été envoyé à votre adresse e-mail.",
            "email": user.email,
            "organization": organization.name,
            "service_domain": profile.service_domain,
            "membership_id": membership.pk,
        },
        status=status.HTTP_201_CREATED,
    )


@require_POST
@csrf_protect
def verify_employee_email(request):
    if _is_rate_limited(request, "employee-verify"):
        return JsonResponse(
            {"detail": "Trop de tentatives. Réessayez plus tard."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"detail": "Un objet JSON est attendu."}, status=400)
    email = payload.get("email")
    code = payload.get("code")
    if not isinstance(email, str) or not isinstance(code, str) or len(code) != 6 or not code.isdigit():
        return JsonResponse({"detail": "Adresse e-mail ou code invalide."}, status=400)

    verification = EmailVerification.objects.select_related("user").filter(
        user__email__iexact=email.strip().lower(),
    ).first()
    if verification is None or verification.expires_at <= timezone.now():
        if verification is not None:
            verification.user.delete()
        return JsonResponse(
            {"detail": "Le code est invalide ou expiré. Recommencez l’inscription."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if verification.attempts >= EMAIL_VERIFICATION_MAX_ATTEMPTS:
        verification.user.delete()
        return JsonResponse(
            {"detail": "Limite de tentatives atteinte. Recommencez l’inscription."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    if not check_password(code, verification.code_hash):
        verification.attempts += 1
        verification.save(update_fields=["attempts"])
        if verification.attempts >= EMAIL_VERIFICATION_MAX_ATTEMPTS:
            verification.user.delete()
            return JsonResponse(
                {"detail": "Limite de tentatives atteinte. Recommencez l’inscription."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        return JsonResponse(
            {"detail": "Le code de validation est incorrect."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = verification.user
    with transaction.atomic():
        user.is_active = True
        user.save(update_fields=["is_active"])
        OrganizationMembership.objects.filter(user=user).update(is_active=True)
        verification.delete()
        for membership in OrganizationMembership.objects.filter(
            user=user, is_active=True
        ).select_related("organization"):
            ActivityLog.objects.create(
                organization=membership.organization,
                actor=user,
                action="employee_registration",
                object_type="auth.User",
                object_id=str(user.pk),
                summary="Validation e-mail et activation du compte employé",
                ip_address=_client_ip(request),
            )
    login(request, user)
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return JsonResponse({"user": ProfileSerializer(profile).data})


@require_POST
@csrf_protect
def resend_employee_verification(request):
    if _is_rate_limited(request, "employee-resend"):
        return JsonResponse(
            {"detail": "Trop de tentatives. Réessayez plus tard."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"detail": "Un objet JSON est attendu."}, status=400)

    email = payload.get("email")
    if not isinstance(email, str):
        return JsonResponse({"email": ["Adresse e-mail invalide."]}, status=400)
    email = email.strip().lower()
    try:
        EmailValidator()(email)
    except ValidationError:
        return JsonResponse({"email": ["Adresse e-mail invalide."]}, status=400)

    generic_response = JsonResponse(
        {
            "detail": (
                "Si cette adresse correspond à un compte employé en attente, "
                "un nouveau code sera envoyé."
            )
        }
    )
    verification_id = EmailVerification.objects.filter(
        user__email__iexact=email,
        user__is_active=False,
    ).values_list("pk", flat=True).first()
    if verification_id is None:
        return generic_response

    try:
        with transaction.atomic():
            verification = (
                EmailVerification.objects.select_for_update()
                .select_related("user")
                .filter(
                    pk=verification_id,
                    user__is_active=False,
                )
                .first()
            )
            if verification is None:
                return generic_response

            sent_at = timezone.now()
            if verification.last_sent_at > sent_at - timedelta(seconds=60):
                return generic_response

            email_code = f"{secrets.randbelow(1_000_000):06d}"
            verification.code_hash = make_password(email_code)
            verification.expires_at = sent_at + EMAIL_VERIFICATION_TTL
            verification.attempts = 0
            verification.last_sent_at = sent_at
            verification.save(
                update_fields=[
                    "code_hash",
                    "expires_at",
                    "attempts",
                    "last_sent_at",
                ]
            )
            sent = send_mail(
                "Nouveau code de validation GMEP GS",
                (
                    f"Bonjour {verification.user.first_name},\n\n"
                    f"Votre nouveau code de validation GMEP GS est : {email_code}\n"
                    "Il expire dans 15 minutes. Seul le dernier code envoyé "
                    "peut être utilisé."
                ),
                settings.DEFAULT_FROM_EMAIL,
                [verification.user.email],
                fail_silently=False,
            )
            if sent != 1:
                raise _EmailDeliveryFailed
    except (OSError, RuntimeError, smtplib.SMTPException, _EmailDeliveryFailed):
        logger.exception("Le renvoi du code de validation par e-mail a échoué.")
        return JsonResponse(
            {"detail": "L’e-mail de validation n’a pas pu être envoyé. Réessayez plus tard."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return generic_response


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def rotate_company_code(request):
    organization = _active_organization(request)
    membership = OrganizationMembership.objects.filter(
        user=request.user, organization=organization, is_active=True,
        role=OrganizationMembership.Role.ADMIN,
    ).select_related("organization").first() if organization else None
    if membership is None:
        return Response(
            {"detail": "Seul l’administrateur de la société peut gérer le mot clé."},
            status=status.HTTP_403_FORBIDDEN,
        )
    code = secrets.token_urlsafe(12)
    membership.organization.enrollment_code_hash = make_password(code)
    membership.organization.save(update_fields=["enrollment_code_hash"])
    ActivityLog.objects.create(
        organization=membership.organization,
        actor=request.user,
        action="company_enrollment_code_rotated",
        object_type="dashboard.Organization",
        object_id=str(membership.organization_id),
        summary="Renouvellement du mot clé d’inscription employé",
        ip_address=_client_ip(request),
    )
    response = Response({"enrollment_code": code})
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def team_progress(request):
    organization = _active_organization(request)
    membership = OrganizationMembership.objects.filter(
        user=request.user, organization=organization, is_active=True,
        role=OrganizationMembership.Role.ADMIN,
    ).select_related("organization").first() if organization else None
    if membership is None:
        return Response(
            {"detail": "Seul l’administrateur de la société peut consulter cette évolution."},
            status=status.HTTP_403_FORBIDDEN,
        )
    employees = OrganizationMembership.objects.filter(
        organization=membership.organization,
        is_active=True,
    ).exclude(role=OrganizationMembership.Role.ADMIN).select_related(
        "user", "user__profile"
    )
    results = []
    for employee_membership in employees:
        activities = ActivityLog.objects.filter(
            organization=membership.organization,
            actor=employee_membership.user,
        )
        modules = activities.values("object_type").annotate(
            actions=Count("id"),
            last_activity=Max("created_at"),
        ).order_by("object_type")
        results.append({
            "first_name": employee_membership.user.first_name,
            "last_name": employee_membership.user.last_name,
            "email": employee_membership.user.email,
            "job_title": employee_membership.user.profile.job_title,
            "service_domain": employee_membership.user.profile.service_domain,
            "modules": list(modules),
        })
    return Response({"employees": results})


def _serialize_module_request(access_request):
    return {
        "id": access_request.pk,
        "module": access_request.module,
        "module_label": MODULES[access_request.module],
        "reason": access_request.reason,
        "status": access_request.status,
        "employee": (
            f"{access_request.membership.user.first_name} "
            f"{access_request.membership.user.last_name}"
        ).strip(),
        "email": access_request.membership.user.email,
        "created_at": access_request.created_at.isoformat(),
    }


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def module_access(request):
    membership = active_membership(request)
    if membership is None:
        return Response(
            {"detail": "Aucun accès actif à une société."},
            status=status.HTTP_403_FORBIDDEN,
        )

    is_manager = membership.role in {
        OrganizationMembership.Role.ADMIN,
        OrganizationMembership.Role.DIRECTOR,
    }
    if request.method == "POST":
        module = request.data.get("module")
        reason = request.data.get("reason")
        if not isinstance(module, str) or module not in MODULES:
            return Response({"module": ["Sélectionnez un module valide."]}, status=400)
        if not isinstance(reason, str) or len(reason.strip()) < 10:
            return Response(
                {"reason": ["Expliquez votre besoin en au moins 10 caractères."]},
                status=400,
            )
        if module in available_modules(membership):
            return Response(
                {"detail": "Votre fonction dispose déjà de ce module."},
                status=status.HTTP_409_CONFLICT,
            )
        if ModuleAccessRequest.objects.filter(
            membership=membership,
            module=module,
            status=ModuleAccessRequest.Status.PENDING,
        ).exists():
            return Response(
                {"detail": "Une demande pour ce module est déjà en attente."},
                status=status.HTTP_409_CONFLICT,
            )
        access_request = ModuleAccessRequest.objects.create(
            membership=membership,
            module=module,
            reason=reason.strip(),
        )
        return Response(
            _serialize_module_request(access_request),
            status=status.HTTP_201_CREATED,
        )

    requests = ModuleAccessRequest.objects.filter(
        membership__organization=membership.organization,
    ).select_related("membership__user")
    if is_manager:
        pending = requests.filter(status=ModuleAccessRequest.Status.PENDING)
        mine = requests.filter(membership=membership)
    else:
        pending = ModuleAccessRequest.objects.none()
        mine = requests.filter(membership=membership)
    return Response({
        "modules": [
            {"key": key, "label": label}
            for key, label in MODULES.items()
        ],
        "available": sorted(available_modules(membership)),
        "requests": [_serialize_module_request(item) for item in mine],
        "pending": [_serialize_module_request(item) for item in pending],
        "can_decide": is_manager,
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def decide_module_access(request, request_id):
    manager = active_membership(request)
    if manager is None or manager.role not in {
        OrganizationMembership.Role.ADMIN,
        OrganizationMembership.Role.DIRECTOR,
    }:
        return Response(
            {"detail": "Seul le directeur ou l’administrateur peut valider les accès."},
            status=status.HTTP_403_FORBIDDEN,
        )
    decision = request.data.get("decision")
    if decision not in {"approve", "reject"}:
        return Response(
            {"decision": ["Choisissez approve ou reject."]},
            status=status.HTTP_400_BAD_REQUEST,
        )
    with transaction.atomic():
        access_request = ModuleAccessRequest.objects.select_for_update().filter(
            pk=request_id,
            membership__organization=manager.organization,
            status=ModuleAccessRequest.Status.PENDING,
        ).select_related("membership__user").first()
        if access_request is None:
            return Response(
                {"detail": "Cette demande n’existe plus ou a déjà été traitée."},
                status=status.HTTP_404_NOT_FOUND,
            )
        access_request.status = (
            ModuleAccessRequest.Status.APPROVED
            if decision == "approve"
            else ModuleAccessRequest.Status.REJECTED
        )
        access_request.decided_by = request.user
        access_request.decided_at = timezone.now()
        access_request.save(update_fields=["status", "decided_by", "decided_at"])
        if decision == "approve":
            membership = access_request.membership
            approved = membership.approved_modules
            if not isinstance(approved, list):
                approved = []
            if access_request.module not in approved:
                membership.approved_modules = [*approved, access_request.module]
                membership.save(update_fields=["approved_modules"])
        ActivityLog.objects.create(
            organization=manager.organization,
            actor=request.user,
            action=f"module_access_{decision}",
            object_type="dashboard.ModuleAccessRequest",
            object_id=str(access_request.pk),
            summary=(
                f"Accès au module « {MODULES[access_request.module]} » "
                f"{'accordé' if decision == 'approve' else 'refusé'}"
            ),
            ip_address=_client_ip(request),
        )
    return Response(_serialize_module_request(access_request))


@require_POST
@csrf_protect
def session_login(request):
    if _is_rate_limited(request, "login"):
        return JsonResponse(
            {"detail": "Trop de tentatives. Réessayez dans 15 minutes."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"detail": "Un objet JSON est attendu."}, status=400)

    email = payload.get("email", "")
    password = payload.get("password")
    if not isinstance(email, str) or not email.strip() or not isinstance(password, str) or len(password) > 256:
        return JsonResponse({"detail": "Identifiants invalides."}, status=400)
    user = authenticate(request, username=email.strip().lower(), password=password)
    if user is None or not user.is_active:
        return JsonResponse({"detail": "Identifiants invalides."}, status=401)

    if not OrganizationMembership.objects.filter(user=user, is_active=True).exists():
        return JsonResponse({"detail": "Aucun accès actif à une société."}, status=403)

    if not settings.MFA_ENABLED:
        return _finish_session_login(request, user)

    try:
        credential = user.two_factor
    except TwoFactorCredential.DoesNotExist:
        credential = None
    if credential and credential.is_enabled:
        request.session["mfa_pending_user_id"] = user.pk
        request.session["mfa_pending_at"] = int(timezone.now().timestamp())
        request.session.set_expiry(300)
        return JsonResponse(
            {"mfa_required": True, "detail": "Saisissez le code de votre application d’authentification."},
            status=status.HTTP_202_ACCEPTED,
        )
    request.session.cycle_key()
    request.session["mfa_enroll_user_id"] = user.pk
    request.session["mfa_enroll_at"] = int(timezone.now().timestamp())
    request.session.set_expiry(600)
    return JsonResponse(
        {
            "mfa_setup_required": True,
            "detail": "Configurez la double authentification pour sécuriser votre compte.",
        },
        status=status.HTTP_202_ACCEPTED,
    )


def _finish_session_login(request, user):
    login(request, user)
    request.session.pop("mfa_pending_user_id", None)
    request.session.pop("mfa_pending_at", None)
    request.session.pop("mfa_enroll_user_id", None)
    request.session.pop("mfa_enroll_at", None)
    request.session.pop("mfa_enroll_secret", None)
    request.session.pop("mfa_enroll_secret_at", None)
    cache.delete(f"auth:login:{_client_ip(request)}")
    profile, _ = UserProfile.objects.get_or_create(user=user)
    for membership in OrganizationMembership.objects.filter(
        user=user, is_active=True
    ).select_related("organization"):
        ActivityLog.objects.create(
            organization=membership.organization,
            actor=user,
            action="login",
            object_type="auth.User",
            object_id=str(user.pk),
            summary="Connexion réussie",
            ip_address=_client_ip(request),
        )
    return JsonResponse({"user": ProfileSerializer(profile).data})


def _pending_enrollment_user(request):
    user_id = request.session.get("mfa_enroll_user_id")
    started_at = request.session.get("mfa_enroll_at", 0)
    if not user_id or time.time() - started_at > 600:
        for key in (
            "mfa_enroll_user_id",
            "mfa_enroll_at",
            "mfa_enroll_secret",
            "mfa_enroll_secret_at",
        ):
            request.session.pop(key, None)
        return None
    user = User.objects.filter(pk=user_id, is_active=True).first()
    if user is None or not OrganizationMembership.objects.filter(
        user=user, is_active=True
    ).exists():
        return None
    try:
        if user.two_factor.is_enabled:
            return None
    except TwoFactorCredential.DoesNotExist:
        pass
    return user


@require_POST
@csrf_protect
def start_mfa_enrollment(request):
    if not settings.MFA_ENABLED:
        return JsonResponse(
            {"detail": "La double authentification est désactivée."},
            status=status.HTTP_410_GONE,
        )
    user = _pending_enrollment_user(request)
    if user is None:
        return JsonResponse(
            {"detail": "La configuration de sécurité a expiré. Reconnectez-vous."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    secret = generate_totp_secret()
    request.session["mfa_enroll_secret"] = encrypt_totp_secret(secret)
    request.session["mfa_enroll_secret_at"] = int(time.time())
    response = JsonResponse({
        "secret": secret,
        "provisioning_uri": provisioning_uri(user, secret),
        "expires_in": 600,
    })
    response["Cache-Control"] = "no-store"
    return response


@require_POST
@csrf_protect
def finish_mfa_enrollment(request):
    if not settings.MFA_ENABLED:
        return JsonResponse(
            {"detail": "La double authentification est désactivée."},
            status=status.HTTP_410_GONE,
        )
    if _is_rate_limited(request, "mfa-enroll"):
        return JsonResponse(
            {"detail": "Trop de codes incorrects. Réessayez plus tard."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    user = _pending_enrollment_user(request)
    encrypted_secret = request.session.get("mfa_enroll_secret")
    secret_started_at = request.session.get("mfa_enroll_secret_at", 0)
    if (
        user is None
        or not isinstance(encrypted_secret, str)
        or time.time() - secret_started_at > 600
    ):
        return JsonResponse(
            {"detail": "La configuration a expiré. Reconnectez-vous et recommencez."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)
    code = payload.get("otp") if isinstance(payload, dict) else None
    secret = decrypt_totp_secret(encrypted_secret)
    counter = matching_counter(secret, code)
    if counter is None:
        return JsonResponse({"otp": ["Code invalide ou expiré."]}, status=400)
    recovery_codes, recovery_hashes = create_recovery_codes()
    TwoFactorCredential.objects.update_or_create(
        user=user,
        defaults={
            "encrypted_secret": encrypt_totp_secret(secret),
            "is_enabled": True,
            "last_verified_counter": counter,
            "recovery_code_hashes": recovery_hashes,
            "enabled_at": timezone.now(),
        },
    )
    response = _finish_session_login(request, user)
    body = json.loads(response.content)
    body["recovery_codes"] = recovery_codes
    response.content = json.dumps(body).encode("utf-8")
    _audit_user_security_event(
        request, "mfa_enable", "Activation obligatoire de l’authentification à deux facteurs"
    )
    response["Cache-Control"] = "private, no-store"
    return response


def _audit_user_security_event(request, action, summary):
    memberships = OrganizationMembership.objects.filter(
        user=request.user, is_active=True
    ).select_related("organization")
    for membership in memberships:
        ActivityLog.objects.create(
            organization=membership.organization,
            actor=request.user,
            action=action,
            object_type="auth.User",
            object_id=str(request.user.pk),
            summary=summary,
            ip_address=_client_ip(request),
        )


@require_POST
@csrf_protect
def session_mfa_verify(request):
    if not settings.MFA_ENABLED:
        return JsonResponse(
            {"detail": "La double authentification est désactivée."},
            status=status.HTTP_410_GONE,
        )
    if _is_rate_limited(request, "mfa-login"):
        return JsonResponse(
            {"detail": "Trop de codes incorrects. Réessayez plus tard."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    pending_user_id = request.session.get("mfa_pending_user_id")
    pending_at = request.session.get("mfa_pending_at")
    if not pending_user_id or not pending_at or time.time() - pending_at > 300:
        request.session.pop("mfa_pending_user_id", None)
        request.session.pop("mfa_pending_at", None)
        return JsonResponse({"detail": "La demande de connexion a expiré."}, status=401)
    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)
    code = payload.get("otp") if isinstance(payload, dict) else None
    if not isinstance(code, str):
        return JsonResponse({"detail": "Code d’authentification invalide."}, status=400)
    user = User.objects.filter(pk=pending_user_id, is_active=True).first()
    if user is None or not OrganizationMembership.objects.filter(
        user=user, is_active=True
    ).exists():
        return JsonResponse({"detail": "Identifiants invalides."}, status=401)
    try:
        credential = user.two_factor
    except TwoFactorCredential.DoesNotExist:
        return JsonResponse({"detail": "La vérification à deux facteurs est indisponible."}, status=401)
    if not verify_and_consume_two_factor_code(credential, code):
        return JsonResponse({"detail": "Code d’authentification invalide."}, status=401)
    cache.delete(f"auth:mfa-login:{_client_ip(request)}")
    return _finish_session_login(request, user)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def two_factor_status(request):
    if not settings.MFA_ENABLED:
        return Response({"enabled": False, "available": False})
    try:
        enabled = request.user.two_factor.is_enabled
    except TwoFactorCredential.DoesNotExist:
        enabled = False
    return Response({"enabled": enabled, "method": "totp"})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def two_factor_setup(request):
    if not settings.MFA_ENABLED:
        return Response(
            {"detail": "La double authentification est désactivée."},
            status=status.HTTP_410_GONE,
        )
    if request.auth is not None:
        return Response(
            {"detail": "Configurez le second facteur depuis une session web sécurisée."},
            status=status.HTTP_403_FORBIDDEN,
        )
    try:
        credential = request.user.two_factor
    except TwoFactorCredential.DoesNotExist:
        credential = None
    if credential and credential.is_enabled:
        return Response({"detail": "L’authentification à deux facteurs est déjà activée."}, status=400)
    secret = generate_totp_secret()
    request.session["mfa_setup_secret"] = encrypt_totp_secret(secret)
    request.session["mfa_setup_at"] = int(time.time())
    return Response(
        {
            "secret": secret,
            "provisioning_uri": provisioning_uri(request.user, secret),
            "expires_in": 600,
        }
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def two_factor_confirm(request):
    if not settings.MFA_ENABLED:
        return Response(
            {"detail": "La double authentification est désactivée."},
            status=status.HTTP_410_GONE,
        )
    if request.auth is not None:
        return Response({"detail": "Utilisez une session web sécurisée."}, status=403)
    encrypted_secret = request.session.get("mfa_setup_secret")
    started_at = request.session.get("mfa_setup_at", 0)
    code = request.data.get("otp")
    if not isinstance(encrypted_secret, str) or time.time() - started_at > 600:
        request.session.pop("mfa_setup_secret", None)
        request.session.pop("mfa_setup_at", None)
        return Response({"detail": "La configuration a expiré. Recommencez."}, status=400)
    secret = decrypt_totp_secret(encrypted_secret)
    counter = matching_counter(secret, code)
    if counter is None:
        return Response({"otp": ["Code invalide ou expiré."]}, status=400)
    recovery_codes, recovery_hashes = create_recovery_codes()
    TwoFactorCredential.objects.update_or_create(
        user=request.user,
        defaults={
            "encrypted_secret": encrypt_totp_secret(secret),
            "is_enabled": True,
            "last_verified_counter": counter,
            "recovery_code_hashes": recovery_hashes,
            "enabled_at": timezone.now(),
        },
    )
    request.session.pop("mfa_setup_secret", None)
    request.session.pop("mfa_setup_at", None)
    _audit_user_security_event(
        request, "mfa_enable", "Activation de l’authentification à deux facteurs"
    )
    return Response(
        {
            "enabled": True,
            "detail": "Authentification à deux facteurs activée. Enregistrez vos codes de secours.",
            "recovery_codes": recovery_codes,
        }
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def two_factor_disable(request):
    if not settings.MFA_ENABLED:
        return Response(
            {"detail": "La double authentification est désactivée."},
            status=status.HTTP_410_GONE,
        )
    if request.auth is not None:
        return Response({"detail": "Utilisez une session web sécurisée."}, status=403)
    password = request.data.get("password")
    code = request.data.get("otp")
    if not isinstance(password, str) or len(password) > 256 or not request.user.check_password(password):
        return Response({"detail": "Le mot de passe est incorrect."}, status=400)
    try:
        credential = request.user.two_factor
    except TwoFactorCredential.DoesNotExist:
        return Response({"detail": "L’authentification à deux facteurs n’est pas activée."}, status=400)
    if not verify_and_consume_two_factor_code(credential, code):
        return Response({"otp": ["Code invalide."]}, status=400)
    credential.delete()
    _audit_user_security_event(
        request, "mfa_disable", "Désactivation de l’authentification à deux facteurs"
    )
    return Response({"enabled": False, "detail": "Authentification à deux facteurs désactivée."})


@require_POST
@csrf_protect
def session_logout(request):
    logout(request)
    return JsonResponse({"detail": "Déconnexion réussie."})


@require_POST
@csrf_protect
def password_reset_request(request):
    if _is_rate_limited(request, "password-reset"):
        return JsonResponse(
            {"detail": "Trop de demandes. Réessayez plus tard."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)
    if not isinstance(payload, dict) or not isinstance(payload.get("email"), str):
        return JsonResponse({"detail": "Adresse e-mail invalide."}, status=400)

    email = payload["email"].strip().lower()
    if len(email) > 254:
        return JsonResponse({"detail": "Adresse e-mail invalide."}, status=400)
    form = PasswordResetForm({"email": email})
    if form.is_valid():
        base_url = getattr(settings, "PUBLIC_BASE_URL", "")
        domain = base_url.split("://", 1)[-1].split("/", 1)[0] or None
        form.save(
            request=request,
            domain_override=domain,
            use_https=not settings.DEBUG,
            subject_template_name="registration/password_reset_subject.txt",
            email_template_name="registration/password_reset_email.html",
        )
    return JsonResponse(
        {"detail": "Si cette adresse est associée à un compte, un e-mail de réinitialisation a été envoyé."}
    )


@require_POST
@csrf_protect
def password_reset_confirm(request):
    if _is_rate_limited(request, "password-reset-confirm"):
        return JsonResponse(
            {"detail": "Trop de tentatives. Réessayez plus tard."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"detail": "Un objet JSON est attendu."}, status=400)

    uidb64 = payload.get("uid")
    token = payload.get("token")
    password = payload.get("password")
    if (
        not isinstance(uidb64, str)
        or not uidb64
        or not isinstance(token, str)
        or not token
        or not isinstance(password, str)
        or not password
        or len(password) > 256
    ):
        return JsonResponse({"detail": "Lien ou mot de passe invalide."}, status=400)
    try:
        user_id = urlsafe_base64_decode(uidb64).decode()
        user = User.objects.get(pk=user_id, is_active=True)
    except (ValueError, UnicodeDecodeError, User.DoesNotExist):
        return JsonResponse({"detail": "Ce lien de réinitialisation n’est plus valide."}, status=400)
    if not default_token_generator.check_token(user, token):
        return JsonResponse({"detail": "Ce lien de réinitialisation n’est plus valide."}, status=400)
    try:
        validate_password(password, user=user)
    except ValidationError as error:
        return JsonResponse({"password": list(error.messages)}, status=400)

    with transaction.atomic():
        user.set_password(password)
        user.save(update_fields=["password"])
        _revoke_user_tokens(user)
    return JsonResponse({"detail": "Mot de passe modifié. Vous pouvez vous connecter."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def password_change(request):
    if request.auth is not None:
        return Response(
            {"detail": "Modifiez le mot de passe depuis une session sécurisée."},
            status=status.HTTP_403_FORBIDDEN,
        )
    current_password = request.data.get("current_password")
    new_password = request.data.get("new_password")
    if (
        not isinstance(current_password, str)
        or len(current_password) > 256
        or not request.user.check_password(current_password)
    ):
        return Response(
            {"current_password": ["Le mot de passe actuel est incorrect."]},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if not isinstance(new_password, str) or len(new_password) > 256:
        return Response(
            {"new_password": ["Saisissez un mot de passe de 256 caractères maximum."]},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        validate_password(new_password, user=request.user)
    except ValidationError as error:
        return Response(
            {"new_password": list(error.messages)},
            status=status.HTTP_400_BAD_REQUEST,
        )
    with transaction.atomic():
        request.user.set_password(new_password)
        request.user.save(update_fields=["password"])
        _revoke_user_tokens(request.user)
        update_session_auth_hash(request, request.user)
    return Response({"detail": "Mot de passe modifié."})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def current_user(request):
    if not OrganizationMembership.objects.filter(
        user=request.user, is_active=True
    ).exists():
        return Response(
            {"detail": "Aucun accès actif à une société."},
            status=status.HTTP_403_FORBIDDEN,
        )
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    return Response(ProfileSerializer(profile).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_kpis(request):
    denied = _role_denied(request, {"admin", "director"})
    if denied:
        return denied
    organization = _active_organization(request)
    if organization is None:
        return Response(
            {"detail": "Aucun accès actif à une société."},
            status=status.HTTP_403_FORBIDDEN,
        )
    return Response(DashboardService.get_dashboard_kpis(organization))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def accounting_trial_balance(request):
    denied = _role_denied(
        request, {"admin", "director", OrganizationMembership.Role.ACCOUNTANT}
    )
    if denied:
        return denied
    organization = _active_organization(request)
    if organization is None:
        return Response(
            {"detail": "Aucun accès actif à une société."},
            status=status.HTTP_403_FORBIDDEN,
        )
    start_date = _parse_optional_date(request.query_params.get("start_date"), "start_date")
    end_date = _parse_optional_date(request.query_params.get("end_date"), "end_date")
    if isinstance(start_date, Response):
        return start_date
    if isinstance(end_date, Response):
        return end_date
    if start_date and end_date and start_date > end_date:
        return Response({"detail": "La date de début doit précéder la date de fin."}, status=400)

    lines = AccountingLine.objects.filter(
        transaction__organization=organization,
        transaction__status=AccountingTransaction.Status.POSTED,
    )
    if start_date:
        lines = lines.filter(transaction__entry_date__gte=start_date)
    if end_date:
        lines = lines.filter(transaction__entry_date__lte=end_date)
    totals_by_account = {
        row["account_id"]: row
        for row in lines.values("account_id").annotate(
            debit=Sum("debit"), credit=Sum("credit")
        )
    }
    accounts = []
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")
    for account in AccountingAccount.objects.filter(organization=organization).order_by("code"):
        totals = totals_by_account.get(account.pk, {})
        debit = Decimal(str(totals.get("debit") or "0")).quantize(Decimal("0.01"))
        credit = Decimal(str(totals.get("credit") or "0")).quantize(Decimal("0.01"))
        total_debit += debit
        total_credit += credit
        accounts.append(
            {
                "account_id": account.pk,
                "code": account.code,
                "name": account.name,
                "account_type": account.account_type,
                "debit": format(debit, "f"),
                "credit": format(credit, "f"),
                "balance": format(debit - credit, "f"),
            }
        )
    return Response(
        {
            "start_date": start_date,
            "end_date": end_date,
            "accounts": accounts,
            "total_debit": format(total_debit, "f"),
            "total_credit": format(total_credit, "f"),
            "is_balanced": total_debit == total_credit,
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def reporting_summary(request):
    denied = _role_denied(request, {"admin", "director"})
    if denied:
        return denied
    organization = _active_organization(request)
    if organization is None:
        return Response(
            {"detail": "Aucun accès actif à une société."},
            status=status.HTTP_403_FORBIDDEN,
        )
    start_date = _parse_optional_date(request.query_params.get("start_date"), "start_date")
    end_date = _parse_optional_date(request.query_params.get("end_date"), "end_date")
    if isinstance(start_date, Response):
        return start_date
    if isinstance(end_date, Response):
        return end_date
    if start_date and end_date and start_date > end_date:
        return Response(
            {"detail": "La date de début doit précéder la date de fin."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    orders = CommandeVente.objects.filter(
        organization=organization,
        status__in=["confirmed", "invoiced", "paid"],
    )
    payroll = PayrollRun.objects.filter(
        organization=organization, status__in=[PayrollRun.Status.APPROVED, PayrollRun.Status.PAID]
    )
    purchase_lines = PurchaseOrderLine.objects.filter(
        purchase_order__organization=organization,
        purchase_order__status__in=[
            PurchaseOrder.Status.APPROVED, PurchaseOrder.Status.RECEIVED
        ],
    )
    if start_date:
        orders = orders.filter(date_creation__date__gte=start_date)
        payroll = payroll.filter(period_end__gte=start_date)
        purchase_lines = purchase_lines.filter(
            purchase_order__created_at__date__gte=start_date
        )
    if end_date:
        orders = orders.filter(date_creation__date__lte=end_date)
        payroll = payroll.filter(period_start__lte=end_date)
        purchase_lines = purchase_lines.filter(
            purchase_order__created_at__date__lte=end_date
        )
    revenue = orders.aggregate(total=Sum("montant"))["total"] or Decimal("0")
    purchases = purchase_lines.aggregate(
        total=Sum(F("quantity") * F("unit_cost"))
    )["total"] or Decimal("0")
    payroll_cost = Payslip.objects.filter(
        payroll_run__in=payroll
    ).aggregate(total=Sum("gross_pay"))["total"] or Decimal("0")
    inventory_value = Produit.objects.filter(
        organization=organization, is_active=True
    ).aggregate(total=Sum(F("stock_actuel") * F("prix_achat")))["total"] or Decimal("0")
    def format_money(amount):
        return format(Decimal(amount).quantize(Decimal("0.01")), "f")
    report = {
        "organization": organization.name,
        "currency": organization.default_currency,
        "period": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
        },
        "metrics": {
            "confirmed_revenue": format_money(revenue),
            "approved_purchase_value": format_money(purchases),
            "approved_payroll_gross": format_money(payroll_cost),
            "inventory_purchase_value": format_money(inventory_value),
            "active_customers": Client.objects.filter(
                organization=organization, is_active=True
            ).count(),
            "active_products": Produit.objects.filter(
                organization=organization, is_active=True
            ).count(),
            "active_employees": Employe.objects.filter(
                organization=organization, is_active=True
            ).count(),
            "production_orders": _period_queryset(
                organization.production_orders.all(), "created_at__date", start_date, end_date
            ).count(),
            "recruitment_applications": _period_queryset(
                organization.applications.all(), "created_at__date", start_date, end_date
            ).count(),
        },
    }
    if request.query_params.get("export") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="gmep-report.csv"'
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(["Indicateur", "Valeur", "Devise"])
        for key, value in report["metrics"].items():
            writer.writerow([key, value, report["currency"] if key.endswith(("revenue", "value", "gross")) else ""])
        return response
    return Response(report)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def reporting_trends(request):
    denied = _role_denied(request, {"admin", "director"})
    if denied:
        return denied
    organization = _active_organization(request)
    if organization is None:
        return Response(
            {"detail": "Aucun accès actif à une société."},
            status=status.HTTP_403_FORBIDDEN,
        )

    start_date = _parse_optional_date(request.query_params.get("start_date"), "start_date")
    end_date = _parse_optional_date(request.query_params.get("end_date"), "end_date")
    if isinstance(start_date, Response):
        return start_date
    if isinstance(end_date, Response):
        return end_date
    if not end_date:
        end_date = timezone.localdate()
    if not start_date:
        month_index = end_date.year * 12 + end_date.month - 1 - 11
        start_date = date(month_index // 12, month_index % 12 + 1, 1)
    if start_date > end_date:
        return Response(
            {"detail": "La date de début doit précéder la date de fin."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    first_month = date(start_date.year, start_date.month, 1)
    last_month = date(end_date.year, end_date.month, 1)
    month_count = (
        (last_month.year - first_month.year) * 12 + last_month.month - first_month.month + 1
    )
    if month_count > 60:
        return Response(
            {"detail": "La période ne peut pas dépasser 60 mois."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    forecast_months = request.query_params.get("forecast_months")
    if forecast_months is not None:
        if not forecast_months.isascii() or not forecast_months.isdigit():
            return Response(
                {"forecast_months": "Utilisez un nombre entier entre 1 et 12."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        forecast_months = int(forecast_months)
        if not 1 <= forecast_months <= 12:
            return Response(
                {"forecast_months": "La prévision doit couvrir de 1 à 12 mois."},
                status=status.HTTP_400_BAD_REQUEST,
            )

    month_keys = []
    current = first_month
    for _ in range(month_count):
        month_keys.append(current.strftime("%Y-%m"))
        month_index = current.year * 12 + current.month
        current = date(month_index // 12, month_index % 12 + 1, 1)

    monthly_values = {
        month: {
            "confirmed_revenue": Decimal("0.00"),
            "approved_purchase_value": Decimal("0.00"),
            "approved_payroll_gross": Decimal("0.00"),
        }
        for month in month_keys
    }

    orders = CommandeVente.objects.filter(
        organization=organization,
        status__in=["confirmed", "invoiced", "paid"],
        date_creation__date__gte=start_date,
        date_creation__date__lte=end_date,
    )
    for row in orders.annotate(month=TruncMonth("date_creation")).values("month").annotate(
        total=Sum("montant")
    ):
        monthly_values[row["month"].strftime("%Y-%m")]["confirmed_revenue"] = (
            row["total"] or Decimal("0.00")
        )

    purchase_lines = PurchaseOrderLine.objects.filter(
        purchase_order__organization=organization,
        purchase_order__status__in=[
            PurchaseOrder.Status.APPROVED, PurchaseOrder.Status.RECEIVED
        ],
        purchase_order__created_at__date__gte=start_date,
        purchase_order__created_at__date__lte=end_date,
    )
    for row in purchase_lines.annotate(
        month=TruncMonth("purchase_order__created_at")
    ).values("month").annotate(total=Sum(F("quantity") * F("unit_cost"))):
        monthly_values[row["month"].strftime("%Y-%m")]["approved_purchase_value"] = (
            row["total"] or Decimal("0.00")
        )

    payroll = PayrollRun.objects.filter(
        organization=organization,
        status__in=[PayrollRun.Status.APPROVED, PayrollRun.Status.PAID],
        period_start__gte=start_date,
        period_start__lte=end_date,
    )
    for row in Payslip.objects.filter(payroll_run__in=payroll).annotate(
        month=TruncMonth("payroll_run__period_start")
    ).values("month").annotate(total=Sum("gross_pay")):
        monthly_values[row["month"].strftime("%Y-%m")]["approved_payroll_gross"] = (
            row["total"] or Decimal("0.00")
        )

    def format_money(amount):
        return format(Decimal(amount).quantize(Decimal("0.01")), "f")

    trends = [
        {
            "month": month,
            **{
                key: format_money(value)
                for key, value in monthly_values[month].items()
            },
        }
        for month in month_keys
    ]
    forecast = None
    if forecast_months is not None:
        forecast_series = []
        if month_count >= 3:
            x_values = [Decimal(index) for index in range(month_count)]
            x_mean = sum(x_values) / month_count
            denominator = sum((x - x_mean) ** 2 for x in x_values)
            forecast_series = [{"month": ""} for _ in range(forecast_months)]
            for key in monthly_values[month_keys[0]]:
                values = [monthly_values[month][key] for month in month_keys]
                y_mean = sum(values) / month_count
                slope = sum(
                    (x - x_mean) * (y - y_mean)
                    for x, y in zip(x_values, values)
                ) / denominator
                intercept = y_mean - slope * x_mean
                for step, row in enumerate(forecast_series):
                    projected = max(
                        Decimal("0"),
                        intercept + slope * Decimal(month_count + step),
                    )
                    row[key] = format_money(projected)

            forecast_date = date(last_month.year, last_month.month, 1)
            for row in forecast_series:
                month_index = forecast_date.year * 12 + forecast_date.month
                forecast_date = date(
                    month_index // 12, month_index % 12 + 1, 1
                )
                row["month"] = forecast_date.strftime("%Y-%m")
        forecast = {
            "available": month_count >= 3,
            "method": "linear_least_squares",
            "history_months": month_count,
            "horizon_months": forecast_months,
            "reason": (
                "" if month_count >= 3
                else "Au moins trois mois d’historique sont nécessaires."
            ),
            "series": forecast_series,
        }
    if request.query_params.get("export") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="gmep-monthly-trends.csv"'
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow([
            "Mois",
            "Revenus confirmés",
            "Achats approuvés",
            "Masse salariale brute validée",
            "Devise",
        ])
        for row in trends:
            writer.writerow([
                row["month"],
                row["confirmed_revenue"],
                row["approved_purchase_value"],
                row["approved_payroll_gross"],
                organization.default_currency,
            ])
        return response

    response_data = {
        "organization": organization.name,
        "currency": organization.default_currency,
        "period": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        },
        "trends": trends,
    }
    if forecast is not None:
        response_data["forecast"] = forecast
    return Response(response_data)


def _period_queryset(queryset, field, start_date, end_date):
    if start_date:
        queryset = queryset.filter(**{f"{field}__gte": start_date})
    if end_date:
        queryset = queryset.filter(**{f"{field}__lte": end_date})
    return queryset


def _parse_optional_date(value, field_name):
    if value is None:
        return None
    parsed = parse_date(value)
    if parsed is None:
        return Response(
            {field_name: ["Utilisez une date au format AAAA-MM-JJ."]},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return parsed


def _active_organization(request):
    memberships = OrganizationMembership.objects.filter(
        user=request.user, is_active=True
    ).select_related("organization")
    requested_id = request.headers.get("X-Organization-ID")
    if requested_id:
        membership = memberships.filter(organization_id=requested_id).first()
        return membership.organization if membership else None
    membership = memberships.order_by("joined_at").first()
    return membership.organization if membership else None


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_overview(request):
    denied = _role_denied(request, {"admin", "director"})
    if denied:
        return denied
    organization = _active_organization(request)
    if organization is None:
        return Response(
            {"detail": "Aucun accès actif à une société."},
            status=status.HTTP_403_FORBIDDEN,
        )

    return Response(
        {
            "kpis": DashboardService.get_dashboard_kpis(organization),
            "low_stock": list(
                Produit.objects.filter(
                    organization=organization,
                    is_active=True,
                    stock_actuel__lte=models_f("stock_minimum"),
                ).values("id", "code", "designation", "stock_actuel", "stock_minimum")[:10]
            ),
            "tasks": list(
                Task.objects.filter(
                    organization=organization,
                    assigned_to=request.user,
                ).exclude(status__in=[Task.Status.DONE, Task.Status.CANCELLED]).values(
                    "id", "title", "due_at", "status"
                )[:10]
            ),
            "notifications": list(
                Notification.objects.filter(
                    organization=organization,
                    recipient=request.user,
                    read_at__isnull=True,
                ).values("id", "title", "message", "created_at")[:10]
            ),
            "recent_activity": list(
                ActivityLog.objects.filter(organization=organization)
                .values("id", "action", "summary", "created_at")[:10]
            ),
            "overdue_orders": CommandeVente.objects.filter(
                organization=organization,
                status__in=["confirmed", "invoiced"],
                due_date__lt=timezone.localdate(),
            ).count(),
            "clients": Client.objects.filter(organization=organization, is_active=True).count(),
            "employees": Employe.objects.filter(organization=organization, is_active=True).count(),
            "suppliers": Supplier.objects.filter(organization=organization, is_active=True).count(),
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def global_search(request):
    denied = _role_denied(request, {"admin", "director"})
    if denied:
        return denied
    organization = _active_organization(request)
    if organization is None:
        return Response(
            {"detail": "Aucun accès actif à une société."},
            status=status.HTTP_403_FORBIDDEN,
        )
    query = request.query_params.get("q", "").strip()
    if len(query) < 2:
        return Response({"results": []})
    if len(query) > 100:
        return Response(
            {"detail": "La recherche est limitée à 100 caractères."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    sources = (
        (
            "clients",
            Client.objects.filter(organization=organization, is_active=True)
            .filter(
                Q(raison_sociale__icontains=query)
                | Q(code_client__icontains=query)
                | Q(email__icontains=query)
            )
            .values("id", "raison_sociale", "code_client")[:5],
            "raison_sociale",
            "code_client",
        ),
        (
            "produits",
            Produit.objects.filter(organization=organization, is_active=True)
            .filter(
                Q(designation__icontains=query)
                | Q(code__icontains=query)
                | Q(barcode__icontains=query)
            )
            .values("id", "designation", "code")[:5],
            "designation",
            "code",
        ),
        (
            "fournisseurs",
            Supplier.objects.filter(organization=organization, is_active=True)
            .filter(Q(name__icontains=query) | Q(code__icontains=query))
            .values("id", "name", "code")[:5],
            "name",
            "code",
        ),
    )
    results = [
        {
            "category": category,
            "id": item["id"],
            "label": item[label_key],
            "reference": item[reference_key],
        }
        for category, items, label_key, reference_key in sources
        for item in items
    ]
    return Response({"results": results[:15]})


def _csv_safe_cell(value):
    if isinstance(value, str) and value.lstrip(" \t\r\n").startswith(
        ("=", "+", "-", "@", "\t", "\r")
    ):
        return "'" + value
    return value


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def data_export(request, resource):
    resource_roles = {
        "clients": {"admin", "director", "sales"},
        "products": {"admin", "director", "storekeeper"},
    }.get(resource, {"admin", "director"})
    denied = _role_denied(request, resource_roles)
    if denied:
        return denied
    organization = _active_organization(request)
    if organization is None:
        return Response({"detail": "Aucun accès actif à une société."}, status=403)
    schemas = {
        "clients": (
            ["code_client", "raison_sociale", "telephone", "email", "adresse"],
            Client.objects.filter(organization=organization).order_by("id"),
            lambda item: [
                item.code_client, item.raison_sociale, item.telephone, item.email, item.adresse
            ],
        ),
        "products": (
            ["code", "designation", "barcode", "description", "prix_achat", "prix_vente", "stock_minimum"],
            Produit.objects.filter(organization=organization).order_by("id"),
            lambda item: [
                item.code, item.designation, item.barcode, item.description,
                item.prix_achat, item.prix_vente, item.stock_minimum,
            ],
        ),
    }
    schema = schemas.get(resource)
    if schema is None:
        return Response({"detail": "Export disponible pour clients ou products."}, status=404)
    headers, queryset, values_for = schema
    if queryset.count() > 20000:
        return Response(
            {"detail": "Limite d’export atteinte (20 000 lignes). Utilisez un filtre ou un export dédié."},
            status=413,
        )
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="gmep-{resource}.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(headers)
    for item in queryset.iterator():
        writer.writerow([_csv_safe_cell(value) for value in values_for(item)])
    return response


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def data_import(request, resource):
    resource_roles = {
        "clients": {"admin", "director", "sales"},
        "products": {"admin", "director", "storekeeper"},
    }.get(resource, {"admin", "director"})
    denied = _role_denied(request, resource_roles)
    if denied:
        return denied
    organization = _active_organization(request)
    if organization is None:
        return Response({"detail": "Aucun accès actif à une société."}, status=403)
    allowed_roles = {
        "clients": {
            OrganizationMembership.Role.ADMIN,
            OrganizationMembership.Role.DIRECTOR,
            OrganizationMembership.Role.SALES,
        },
        "products": {
            OrganizationMembership.Role.ADMIN,
            OrganizationMembership.Role.DIRECTOR,
            OrganizationMembership.Role.STOREKEEPER,
        },
    }
    required_headers = {
        "clients": ["code_client", "raison_sociale", "telephone", "email", "adresse"],
        "products": [
            "code", "designation", "barcode", "description", "prix_achat",
            "prix_vente", "stock_minimum",
        ],
    }
    if resource not in required_headers:
        return Response({"detail": "Import disponible pour clients ou products."}, status=404)
    membership = OrganizationMembership.objects.filter(
        organization=organization, user=request.user, is_active=True
    ).first()
    if membership is None or membership.role not in allowed_roles[resource]:
        return Response({"detail": "Votre rôle ne permet pas cet import."}, status=403)
    uploaded_file = request.FILES.get("file")
    if uploaded_file is None:
        return Response({"file": ["Joignez un fichier CSV."]}, status=400)
    if uploaded_file.size > 2 * 1024 * 1024:
        return Response({"file": ["La taille maximale est de 2 Mo."]}, status=413)
    try:
        text = uploaded_file.read().decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text), strict=True)
        if reader.fieldnames != required_headers[resource]:
            return Response(
                {"headers": [f"Colonnes attendues, dans cet ordre : {', '.join(required_headers[resource])}."]},
                status=400,
            )
        rows = []
        errors = []
        seen_codes = set()
        for line_number, row in enumerate(reader, start=2):
            if line_number > 1001:
                return Response({"file": ["Limite de 1 000 lignes dépassée."]}, status=413)
            if not any((value or "").strip() for value in row.values()):
                continue
            if None in row or any(value is None for value in row.values()):
                errors.append({"line": line_number, "detail": "Nombre de colonnes incorrect."})
                continue
            row = {key: (value or "").strip() for key, value in row.items()}
            code_field = "code_client" if resource == "clients" else "code"
            code = row[code_field]
            if not code:
                errors.append({"line": line_number, "detail": f"{code_field} est obligatoire."})
                continue
            if code in seen_codes:
                errors.append({"line": line_number, "detail": "Code en doublon dans le fichier."})
                continue
            seen_codes.add(code)
            model = Client if resource == "clients" else Produit
            if model.objects.filter(organization=organization, **{code_field: code}).exists():
                errors.append({"line": line_number, "detail": "Ce code existe déjà dans la société."})
                continue
            if resource == "products":
                for field in ("prix_achat", "prix_vente", "stock_minimum"):
                    try:
                        amount = Decimal(row[field])
                        if not amount.is_finite() or amount < 0:
                            raise ValueError
                        row[field] = amount
                    except (ArithmeticError, ValueError):
                        errors.append({"line": line_number, "field": field, "detail": "Montant invalide ou négatif."})
            rows.append((line_number, row))
        if errors:
            return Response({"errors": errors[:50], "total_errors": len(errors)}, status=400)
        if not rows:
            return Response({"detail": "Le fichier ne contient aucune ligne exploitable."}, status=400)
    except (UnicodeDecodeError, csv.Error):
        return Response({"file": ["CSV UTF-8 invalide."]}, status=400)

    serializer_class = ClientSerializer if resource == "clients" else ProductSerializer
    try:
        with transaction.atomic():
            for line_number, row in rows:
                serializer = serializer_class(
                    data=row, context={"request": request}
                )
                if not serializer.is_valid():
                    raise ValueError(
                        f"Ligne {line_number} : {serializer.errors}"
                    )
                serializer.save(organization=organization)
            ActivityLog.objects.create(
                organization=organization,
                actor=request.user,
                action=f"{resource}_csv_import",
                object_type=resource,
                object_id="",
                summary=f"Import CSV de {len(rows)} lignes ({resource})",
                ip_address=request.META.get("REMOTE_ADDR"),
            )
    except ValueError as error:
        return Response({"detail": str(error)}, status=400)
    except IntegrityError:
        return Response(
            {"detail": "Conflit de données pendant l’import ; aucune ligne n’a été importée."},
            status=409,
        )
    return Response({"imported": len(rows), "resource": resource}, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def data_import_template(request, resource):
    headers = {
        "clients": ["code_client", "raison_sociale", "telephone", "email", "adresse"],
        "products": [
            "code", "designation", "barcode", "description", "prix_achat",
            "prix_vente", "stock_minimum",
        ],
    }.get(resource)
    if headers is None:
        return Response({"detail": "Modèle disponible pour clients ou products."}, status=404)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="gmep-{resource}-template.csv"'
    response.write("\ufeff")
    csv.writer(response).writerow(headers)
    return response


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def bank_statement_import(request):
    organization = _active_organization(request)
    if organization is None:
        return Response({"detail": "Aucun accès actif à une société."}, status=403)
    membership = OrganizationMembership.objects.filter(
        organization=organization, user=request.user, is_active=True
    ).first()
    if membership is None or membership.role not in {
        OrganizationMembership.Role.ADMIN, OrganizationMembership.Role.DIRECTOR,
        OrganizationMembership.Role.ACCOUNTANT,
    }:
        return Response({"detail": "Votre rôle ne permet pas l’import bancaire."}, status=403)
    try:
        account_id = int(request.data.get("account"))
    except (TypeError, ValueError):
        return Response({"account": ["Un compte bancaire valide est requis."]}, status=400)
    account = BankAccount.objects.filter(
        pk=account_id, organization=organization, is_active=True
    ).first()
    if account is None:
        return Response({"account": ["Compte bancaire introuvable."]}, status=404)
    uploaded_file = request.FILES.get("file")
    if uploaded_file is None:
        return Response({"file": ["Joignez un relevé CSV."]}, status=400)
    if uploaded_file.size > 2 * 1024 * 1024:
        return Response({"file": ["La taille maximale est de 2 Mo."]}, status=413)
    expected_headers = ["date", "reference", "description", "debit", "credit"]
    try:
        reader = csv.DictReader(
            io.StringIO(uploaded_file.read().decode("utf-8-sig")), strict=True
        )
        if reader.fieldnames != expected_headers:
            return Response(
                {"headers": [f"Colonnes attendues : {', '.join(expected_headers)}."]},
                status=400,
            )
        parsed_rows = []
        errors = []
        for line_number, row in enumerate(reader, start=2):
            if line_number > 2001:
                return Response({"file": ["Limite de 2 000 lignes dépassée."]}, status=413)
            if not any((value or "").strip() for value in row.values()):
                continue
            try:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError
                transaction_date = parse_date((row.get("date") or "").strip())
                debit = Decimal((row.get("debit") or "").strip())
                credit = Decimal((row.get("credit") or "").strip())
                if (
                    transaction_date is None
                    or not debit.is_finite()
                    or not credit.is_finite()
                    or debit < 0
                    or credit < 0
                    or ((debit > 0) == (credit > 0))
                ):
                    raise ValueError
                description = (row.get("description") or "").strip()
                if not description:
                    raise ValueError
                parsed_rows.append({
                    "transaction_date": transaction_date,
                    "reference": (row.get("reference") or "").strip()[:100],
                    "description": description[:255],
                    "debit": debit,
                    "credit": credit,
                })
            except (ArithmeticError, ValueError):
                errors.append({"line": line_number, "detail": "Date, description ou montants invalides."})
        if errors:
            return Response({"errors": errors[:50], "total_errors": len(errors)}, status=400)
        if not parsed_rows:
            return Response({"detail": "Le fichier ne contient aucune opération exploitable."}, status=400)
        keys = [
            (row["transaction_date"], row["reference"], row["debit"], row["credit"])
            for row in parsed_rows
        ]
        if len(keys) != len(set(keys)):
            return Response({"detail": "Le fichier contient des opérations en doublon."}, status=400)
        with transaction.atomic():
            for row in parsed_rows:
                if BankStatementLine.objects.filter(account=account, **row).exists():
                    raise ValueError("Une ou plusieurs opérations existent déjà dans ce compte.")
            BankStatementLine.objects.bulk_create([
                BankStatementLine(account=account, **row) for row in parsed_rows
            ])
            ActivityLog.objects.create(
                organization=organization,
                actor=request.user,
                action="bank_statement_import",
                object_type="dashboard.BankAccount",
                object_id=str(account.pk),
                summary=f"Import de {len(parsed_rows)} lignes de relevé bancaire",
                ip_address=request.META.get("REMOTE_ADDR"),
            )
    except (UnicodeDecodeError, csv.Error):
        return Response({"file": ["CSV UTF-8 invalide."]}, status=400)
    except ValueError as error:
        return Response({"detail": str(error)}, status=409)
    except IntegrityError:
        return Response(
            {"detail": "Conflit avec un relevé déjà importé ; aucune ligne n’a été ajoutée."},
            status=409,
        )
    return Response({"imported": len(parsed_rows), "account": account.pk}, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def download_document(request, pk):
    organization = _active_organization(request)
    if organization is None:
        return Response({"detail": "Aucun accès actif à une société."}, status=403)
    document = get_object_or_404(
        OrganizationDocument, pk=pk, organization=organization
    )
    file_handle = document.file.open("rb")
    ActivityLog.objects.create(
        organization=organization,
        actor=request.user,
        action="organization_document_download",
        object_type="dashboard.OrganizationDocument",
        object_id=str(document.pk),
        summary=f"Téléchargement du document « {document.title} »",
        ip_address=request.META.get("REMOTE_ADDR"),
    )
    response = FileResponse(
        file_handle,
        as_attachment=True,
        filename=document.original_filename,
        content_type="application/octet-stream",
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


def models_f(field_name):
    return F(field_name)
