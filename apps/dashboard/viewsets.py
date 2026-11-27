from django.db import transaction
from django.db.models import Q, Sum
from decimal import Decimal
from django.utils import timezone
from rest_framework import filters, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import MethodNotAllowed
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import (
    AccountingAccount,
    AccountingJournal,
    AccountingTransaction,
    ActivityLog,
    BankAccount,
    BankStatementLine,
    BillOfMaterials,
    CalendarEvent,
    Client,
    CommandeVente,
    Equipment,
    Employe,
    InternalMessage,
    JurisdictionRuleSet,
    Notification,
    Organization,
    OrganizationDocument,
    OrganizationMembership,
    PayrollRun,
    ProductionOrder,
    PurchaseOrder,
    PurchaseOrderLine,
    Produit,
    ProcurementTender,
    StockMovement,
    Supplier,
    TenderBid,
    Task,
    TaxDeclaration,
    MaintenanceWorkOrder,
    RecruitmentApplication,
)
from .accounting_services import (
    post_accounting_transaction,
    reverse_accounting_transaction,
)
from .permissions import HasOrganizationMembership, OrganizationRolePermission
from .serializers import (
    ActivityLogSerializer,
    BankAccountSerializer,
    BankStatementLineSerializer,
    BillOfMaterialsSerializer,
    AccountingAccountSerializer,
    AccountingJournalSerializer,
    AccountingTransactionSerializer,
    CalendarEventSerializer,
    ClientSerializer,
    EmployeeSerializer,
    EquipmentSerializer,
    InternalMessageSerializer,
    JurisdictionRuleSetSerializer,
    NotificationSerializer,
    MaintenanceWorkOrderSerializer,
    OrganizationSerializer,
    OrganizationDocumentSerializer,
    PayrollRunSerializer,
    ProductionOrderSerializer,
    PurchaseOrderSerializer,
    ProductSerializer,
    ProcurementTenderSerializer,
    SalesOrderSerializer,
    StockMovementSerializer,
    SupplierSerializer,
    TenderBidSerializer,
    TaskSerializer,
    TaxDeclarationSerializer,
    RecruitmentApplicationSerializer,
)


class ERPPagePagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100


class OrganizationScopedViewSet(viewsets.ModelViewSet):
    permission_classes = [
        IsAuthenticated,
        HasOrganizationMembership,
        OrganizationRolePermission,
    ]
    pagination_class = ERPPagePagination
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = []
    ordering_fields = ["id"]
    organization_field = "organization"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        memberships = OrganizationMembership.objects.filter(
            user=request.user, is_active=True
        ).select_related("organization")
        requested_id = request.headers.get("X-Organization-ID")
        if requested_id:
            membership = memberships.filter(organization_id=requested_id).first()
        else:
            membership = memberships.order_by("joined_at").first()
        if membership is None:
            raise PermissionDenied("Vous n’avez pas accès à cette société.")
        request.organization = membership.organization
        request.organization_membership = membership

    def get_queryset(self):
        model = self.serializer_class.Meta.model
        queryset = model.objects.filter(
            **{self.organization_field: self.request.organization}
        )
        return queryset.order_by(*self.ordering_fields)

    def perform_create(self, serializer):
        instance = serializer.save(
            **{self.organization_field: self.request.organization}
        )
        self._write_audit("create", instance, "Création")

    @transaction.atomic
    def perform_update(self, serializer):
        before = self.get_serializer(self.get_object()).data
        instance = serializer.save()
        after = self.get_serializer(instance).data
        changes = {
            key: {"before": before.get(key), "after": after.get(key)}
            for key in after
            if before.get(key) != after.get(key)
        }
        self._write_audit("update", instance, "Modification", changes)

    def perform_destroy(self, instance):
        with transaction.atomic():
            self._write_audit("delete", instance, "Suppression")
            instance.delete()

    def _write_audit(self, action_name, instance, verb, changes=None):
        ActivityLog.objects.create(
            organization=self.request.organization,
            actor=self.request.user,
            action=action_name,
            object_type=instance._meta.label,
            object_id=str(instance.pk),
            summary=f"{verb} : {instance}",
            changes=changes or {},
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )


class OrganizationViewSet(
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = OrganizationSerializer
    permission_classes = [
        IsAuthenticated,
        HasOrganizationMembership,
        OrganizationRolePermission,
    ]

    def get_queryset(self):
        return Organization.objects.filter(
            memberships__user=self.request.user,
            memberships__is_active=True,
        ).distinct()

    def get_object(self):
        memberships = OrganizationMembership.objects.filter(
            user=self.request.user, is_active=True
        ).select_related("organization")
        organization_id = self.request.headers.get("X-Organization-ID")
        membership = memberships.filter(
            organization_id=organization_id
        ).first() if organization_id else memberships.order_by("joined_at").first()
        if membership is None:
            raise PermissionDenied("Vous n’avez pas accès à cette société.")
        self.request.organization_membership = membership
        if self.request.method not in ("GET", "HEAD", "OPTIONS") and membership.role != "admin":
            raise PermissionDenied("Seuls les administrateurs peuvent modifier la société.")
        return membership.organization

    def perform_update(self, serializer):
        super().perform_update(serializer)


class ClientViewSet(OrganizationScopedViewSet):
    serializer_class = ClientSerializer
    search_fields = ["code_client", "raison_sociale", "email", "telephone"]
    ordering_fields = ["raison_sociale", "date_creation"]


class ProductViewSet(OrganizationScopedViewSet):
    serializer_class = ProductSerializer
    search_fields = ["code", "designation", "barcode"]
    ordering_fields = ["designation", "stock_actuel", "prix_vente"]


class SalesOrderViewSet(OrganizationScopedViewSet):
    serializer_class = SalesOrderSerializer
    search_fields = ["numero", "client__raison_sociale"]
    ordering_fields = ["numero", "montant", "date_creation", "due_date", "status"]


class EmployeeViewSet(OrganizationScopedViewSet):
    serializer_class = EmployeeSerializer
    search_fields = ["matricule", "nom", "prenom", "email"]
    ordering_fields = ["nom", "prenom", "hire_date"]


class SupplierViewSet(OrganizationScopedViewSet):
    serializer_class = SupplierSerializer
    search_fields = ["code", "name", "email", "phone"]
    ordering_fields = ["name", "created_at"]


class BankAccountViewSet(OrganizationScopedViewSet):
    serializer_class = BankAccountSerializer
    search_fields = ["name", "bank_name"]
    ordering_fields = ["name", "currency"]

    @transaction.atomic
    def perform_update(self, serializer):
        account = BankAccount.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        new_ledger_account = serializer.validated_data.get(
            "accounting_account", account.accounting_account
        )
        if (
            account.statement_lines.exists()
            and getattr(new_ledger_account, "pk", None) != account.accounting_account_id
        ):
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                "Le compte comptable ne peut plus être modifié après l’import d’un relevé."
            )
        serializer.instance = account
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        if instance.statement_lines.exists():
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Un compte contenant des relevés ne peut pas être supprimé.")
        super().perform_destroy(instance)


class BankStatementLineViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = BankStatementLineSerializer
    permission_classes = [
        IsAuthenticated, HasOrganizationMembership, OrganizationRolePermission
    ]
    pagination_class = ERPPagePagination
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["reference", "description", "account__name"]
    ordering_fields = ["transaction_date", "debit", "credit", "imported_at"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.request.organization = _organization_for_request(request)

    def get_queryset(self):
        return BankStatementLine.objects.filter(
            account__organization=self.request.organization
        ).select_related("account", "accounting_transaction")

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def reconcile(self, request, pk=None):
        statement_line = self.get_object()
        if statement_line.accounting_transaction_id:
            return Response({"detail": "Cette ligne est déjà rapprochée."}, status=400)
        account = statement_line.account
        if not account.accounting_account_id:
            return Response(
                {"detail": "Associez d’abord un compte comptable au compte bancaire."},
                status=400,
            )
        try:
            transaction_id = int(request.data.get("accounting_transaction"))
        except (TypeError, ValueError):
            return Response(
                {"accounting_transaction": ["Un identifiant d’écriture valide est requis."]},
                status=400,
            )
        accounting_entry = AccountingTransaction.objects.select_for_update().filter(
            pk=transaction_id,
            organization=self.request.organization,
            status=AccountingTransaction.Status.POSTED,
            entry_date=statement_line.transaction_date,
        ).first()
        if accounting_entry is None:
            return Response({"detail": "Écriture comptabilisée introuvable pour cette date."}, status=400)
        matching_totals = accounting_entry.lines.filter(
            account_id=account.accounting_account_id
        ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
        if (
            (matching_totals["debit"] or Decimal("0")) != statement_line.debit
            or (matching_totals["credit"] or Decimal("0")) != statement_line.credit
        ):
            return Response(
                {"detail": "Les montants débit/crédit ne correspondent pas au relevé bancaire."},
                status=400,
            )
        if BankStatementLine.objects.filter(accounting_transaction=accounting_entry).exclude(
            pk=statement_line.pk
        ).exists():
            return Response({"detail": "Cette écriture est déjà rapprochée."}, status=400)
        statement_line.accounting_transaction = accounting_entry
        statement_line.save(update_fields=["accounting_transaction"])
        self._write_audit("bank_reconcile", statement_line, "Rapprochement bancaire")
        return Response(self.get_serializer(statement_line).data)

    def _write_audit(self, action_name, instance, summary):
        ActivityLog.objects.create(
            organization=self.request.organization,
            actor=self.request.user,
            action=action_name,
            object_type=instance._meta.label,
            object_id=str(instance.pk),
            summary=summary,
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )


class ProcurementTenderViewSet(OrganizationScopedViewSet):
    serializer_class = ProcurementTenderSerializer
    search_fields = ["reference", "title", "description"]
    ordering_fields = ["created_at", "closes_at", "status", "reference"]

    def get_queryset(self):
        return super().get_queryset().prefetch_related("bids__supplier")

    def perform_update(self, serializer):
        if self.get_object().status != ProcurementTender.Status.DRAFT:
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Seul un appel d’offres en brouillon peut être modifié.")
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        if instance.status != ProcurementTender.Status.DRAFT or instance.bids.exists():
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                "Seul un appel d’offres brouillon sans offre peut être supprimé."
            )
        super().perform_destroy(instance)

    @transaction.atomic
    def perform_create(self, serializer):
        tender = serializer.save(
            organization=self.request.organization, created_by=self.request.user
        )
        self._write_audit("tender_create", tender, "Création d’appel d’offres")

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def publish(self, request, pk=None):
        tender = ProcurementTender.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if tender.status != ProcurementTender.Status.DRAFT or tender.closes_at <= timezone.now():
            return Response({"detail": "Seul un appel d’offres brouillon avec une échéance future peut être publié."}, status=400)
        tender.status = ProcurementTender.Status.OPEN
        tender.published_at = timezone.now()
        tender.save(update_fields=["status", "published_at"])
        self._write_audit("tender_publish", tender, "Publication d’appel d’offres")
        return Response(self.get_serializer(tender).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def close(self, request, pk=None):
        tender = ProcurementTender.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if tender.status != ProcurementTender.Status.OPEN:
            return Response({"detail": "Seul un appel d’offres ouvert peut être clôturé."}, status=400)
        tender.status = ProcurementTender.Status.CLOSED
        tender.save(update_fields=["status"])
        self._write_audit("tender_close", tender, "Clôture d’appel d’offres")
        return Response(self.get_serializer(tender).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, pk=None):
        tender = ProcurementTender.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if tender.status not in (
            ProcurementTender.Status.DRAFT,
            ProcurementTender.Status.OPEN,
            ProcurementTender.Status.CLOSED,
        ):
            return Response({"detail": "Cet appel d’offres ne peut plus être annulé."}, status=400)
        tender.status = ProcurementTender.Status.CANCELLED
        tender.save(update_fields=["status"])
        self._write_audit("tender_cancel", tender, "Annulation d’appel d’offres")
        return Response(self.get_serializer(tender).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def award(self, request, pk=None):
        tender = ProcurementTender.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if tender.status != ProcurementTender.Status.CLOSED:
            return Response({"detail": "Clôturez l’appel d’offres avant son attribution."}, status=400)
        try:
            bid_id = int(request.data.get("bid"))
        except (TypeError, ValueError):
            return Response({"bid": ["Une proposition valide est requise."]}, status=400)
        bid = tender.bids.filter(pk=bid_id).first()
        if bid is None:
            return Response({"bid": ["La proposition ne correspond pas à cet appel d’offres."]}, status=400)
        tender.awarded_bid = bid
        tender.status = ProcurementTender.Status.AWARDED
        tender.save(update_fields=["awarded_bid", "status"])
        self._write_audit("tender_award", tender, "Attribution d’appel d’offres")
        return Response(self.get_serializer(tender).data)


class TenderBidViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = TenderBidSerializer
    permission_classes = [
        IsAuthenticated, HasOrganizationMembership, OrganizationRolePermission
    ]
    pagination_class = ERPPagePagination
    organization_field = "tender__organization"
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["tender__reference", "supplier__name"]
    ordering_fields = ["submitted_at", "amount"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.request.organization = _organization_for_request(request)

    def get_queryset(self):
        return TenderBid.objects.filter(
            tender__organization=self.request.organization
        ).select_related("tender", "supplier")

    @transaction.atomic
    def perform_create(self, serializer):
        bid = serializer.save(currency=self.request.organization.default_currency)
        ActivityLog.objects.create(
            organization=self.request.organization,
            actor=self.request.user,
            action="tender_bid",
            object_type=bid._meta.label,
            object_id=str(bid.pk),
            summary=f"Réception d’une proposition pour {bid.tender.reference}",
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )


class OrganizationDocumentViewSet(OrganizationScopedViewSet):
    serializer_class = OrganizationDocumentSerializer
    search_fields = ["title", "category", "original_filename"]
    ordering_fields = ["uploaded_at", "title", "category"]
    http_method_names = ["get", "post", "head", "options"]

    def perform_create(self, serializer):
        document = serializer.save(
            organization=self.request.organization, uploaded_by=self.request.user
        )
        self._write_audit("document_upload", document, "Ajout d’une pièce documentaire")

class StockMovementViewSet(OrganizationScopedViewSet):
    serializer_class = StockMovementSerializer
    search_fields = ["product__code", "product__designation", "reference"]
    ordering_fields = ["created_at", "movement_type"]

    def update(self, request, *args, **kwargs):
        raise MethodNotAllowed(request.method)

    def partial_update(self, request, *args, **kwargs):
        raise MethodNotAllowed(request.method)

    def destroy(self, request, *args, **kwargs):
        raise MethodNotAllowed(request.method)

    @transaction.atomic
    def perform_create(self, serializer):
        product = serializer.validated_data["product"]
        product = Produit.objects.select_for_update().get(
            pk=product.pk, organization=self.request.organization
        )
        movement_type = serializer.validated_data["movement_type"]
        quantity = serializer.validated_data["quantity"]

        if movement_type == StockMovement.MovementType.OUT:
            if product.stock_actuel < quantity:
                from rest_framework.exceptions import ValidationError

                raise ValidationError({"quantity": "Le stock disponible est insuffisant."})
            product.stock_actuel -= quantity
        elif movement_type == StockMovement.MovementType.IN:
            product.stock_actuel += quantity
        else:
            product.stock_actuel = quantity
        product.save(update_fields=["stock_actuel"])

        instance = serializer.save(
            organization=self.request.organization,
            created_by=self.request.user,
        )
        self._write_audit("stock_movement", instance, "Mouvement de stock")


class PurchaseOrderViewSet(OrganizationScopedViewSet):
    serializer_class = PurchaseOrderSerializer
    search_fields = ["reference", "supplier__name"]
    ordering_fields = ["created_at", "expected_at", "reference", "status"]

    def get_queryset(self):
        return super().get_queryset().select_related("supplier", "created_by", "approved_by").prefetch_related(
            "lines__product"
        )

    @transaction.atomic
    def perform_create(self, serializer):
        order = serializer.save(
            organization=self.request.organization, created_by=self.request.user
        )
        self._write_audit("purchase_create", order, "Création de commande d’achat")

    @transaction.atomic
    def perform_update(self, serializer):
        if self.get_object().status != PurchaseOrder.Status.DRAFT:
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Seule une commande en brouillon peut être modifiée.")
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        if instance.status != PurchaseOrder.Status.DRAFT:
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Seule une commande en brouillon peut être supprimée.")
        super().perform_destroy(instance)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def submit(self, request, pk=None):
        order = PurchaseOrder.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if order.status != PurchaseOrder.Status.DRAFT or not order.lines.exists():
            return Response({"detail": "Seule une commande brouillon non vide peut être soumise."}, status=400)
        order.status = PurchaseOrder.Status.SUBMITTED
        order.save(update_fields=["status"])
        self._write_audit("purchase_submit", order, "Soumission de commande d’achat")
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def approve(self, request, pk=None):
        order = PurchaseOrder.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if order.status != PurchaseOrder.Status.SUBMITTED:
            return Response({"detail": "Seule une commande soumise peut être approuvée."}, status=400)
        order.status = PurchaseOrder.Status.APPROVED
        order.approved_by = request.user
        order.save(update_fields=["status", "approved_by"])
        self._write_audit("purchase_approve", order, "Approbation de commande d’achat")
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def receive(self, request, pk=None):
        order = PurchaseOrder.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if order.status != PurchaseOrder.Status.APPROVED:
            return Response({"detail": "Seule une commande approuvée peut être réceptionnée."}, status=400)
        lines = list(order.lines.select_related("product").order_by("product_id"))
        for line in lines:
            product = Produit.objects.select_for_update().get(
                pk=line.product_id, organization=self.request.organization
            )
            product.stock_actuel += line.quantity
            product.save(update_fields=["stock_actuel"])
            StockMovement.objects.create(
                organization=self.request.organization,
                product=product,
                movement_type=StockMovement.MovementType.IN,
                quantity=line.quantity,
                reference=order.reference,
                note=f"Réception commande d’achat {order.reference}",
                created_by=request.user,
            )
        order.status = PurchaseOrder.Status.RECEIVED
        order.received_at = timezone.now()
        order.save(update_fields=["status", "received_at"])
        self._write_audit("purchase_receive", order, "Réception de commande d’achat")
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, pk=None):
        order = PurchaseOrder.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if order.status not in (PurchaseOrder.Status.DRAFT, PurchaseOrder.Status.SUBMITTED):
            return Response({"detail": "Cette commande ne peut plus être annulée."}, status=400)
        order.status = PurchaseOrder.Status.CANCELLED
        order.save(update_fields=["status"])
        self._write_audit("purchase_cancel", order, "Annulation de commande d’achat")
        return Response(self.get_serializer(order).data)


class TaskViewSet(OrganizationScopedViewSet):
    serializer_class = TaskSerializer
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "due_at", "status"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.query_params.get("mine") == "true":
            queryset = queryset.filter(assigned_to=self.request.user)
        return queryset

    def perform_create(self, serializer):
        instance = serializer.save(
            organization=self.request.organization,
            created_by=self.request.user,
        )
        self._write_audit("create", instance, "Création de tâche")


class NotificationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated, HasOrganizationMembership]
    pagination_class = ERPPagePagination

    def get_queryset(self):
        return Notification.objects.filter(
            organization=self.request.organization,
            recipient=self.request.user,
        )

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.request.organization = _organization_for_request(request)

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response(self.get_serializer(notification).data)


class ActivityLogViewSet(
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = ActivityLogSerializer
    permission_classes = [IsAuthenticated, HasOrganizationMembership]
    pagination_class = ERPPagePagination

    def get_queryset(self):
        return ActivityLog.objects.filter(organization=self.request.organization)

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.request.organization = _organization_for_request(request)


class InternalMessageViewSet(OrganizationScopedViewSet):
    serializer_class = InternalMessageSerializer
    search_fields = ["subject", "body", "sender__email"]
    ordering_fields = ["created_at", "subject"]

    def get_queryset(self):
        return super().get_queryset().filter(
            Q(sender=self.request.user) | Q(recipient=self.request.user)
        )

    def perform_create(self, serializer):
        instance = serializer.save(
            organization=self.request.organization,
            sender=self.request.user,
        )
        self._write_audit("message", instance, "Envoi de message")

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        message = self.get_object()
        if message.recipient_id != request.user.id:
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Seul le destinataire peut marquer ce message comme lu.")
        if message.read_at is None:
            message.read_at = timezone.now()
            message.save(update_fields=["read_at"])
        return Response(self.get_serializer(message).data)


class CalendarEventViewSet(OrganizationScopedViewSet):
    serializer_class = CalendarEventSerializer
    search_fields = ["title", "description"]
    ordering_fields = ["starts_at", "ends_at", "title"]

    def perform_create(self, serializer):
        instance = serializer.save(
            organization=self.request.organization,
            created_by=self.request.user,
        )
        self._write_audit("create", instance, "Création d’événement")


class AccountingTransactionViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = AccountingTransactionSerializer
    permission_classes = [
        IsAuthenticated, HasOrganizationMembership, OrganizationRolePermission
    ]
    pagination_class = ERPPagePagination
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["reference", "description", "lines__account__code"]
    ordering_fields = ["entry_date", "reference", "created_at"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.request.organization = _organization_for_request(request)

    def get_queryset(self):
        return AccountingTransaction.objects.filter(
            organization=self.request.organization
        ).select_related("journal", "created_by", "posted_by").prefetch_related(
            "lines__account"
        ).distinct()

    @transaction.atomic
    def perform_create(self, serializer):
        entry = serializer.save(
            organization=self.request.organization,
            created_by=self.request.user,
        )
        self._write_audit(entry, "create", "Création d’écriture comptable")

    @action(detail=True, methods=["post"])
    def post(self, request, pk=None):
        entry = self.get_object()
        entry = post_accounting_transaction(entry, request.user, request)
        return Response(self.get_serializer(entry).data)

    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        entry = self.get_object()
        reversal = reverse_accounting_transaction(entry, request.user, request)
        return Response(self.get_serializer(reversal).data, status=201)

    def _write_audit(self, entry, action_name, summary):
        ActivityLog.objects.create(
            organization=self.request.organization,
            actor=self.request.user,
            action=action_name,
            object_type="dashboard.AccountingTransaction",
            object_id=str(entry.pk),
            summary=f"{summary} : {entry.reference}",
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )


class AccountingAccountViewSet(OrganizationScopedViewSet):
    serializer_class = AccountingAccountSerializer
    search_fields = ["code", "name", "account_type"]
    ordering_fields = ["code", "name", "account_type"]


class JurisdictionRuleSetViewSet(OrganizationScopedViewSet):
    serializer_class = JurisdictionRuleSetSerializer
    ordering_fields = ["effective_from", "created_at", "country_code"]

    def get_queryset(self):
        return super().get_queryset().select_related("created_by", "verified_by")

    def perform_create(self, serializer):
        rule_set = serializer.save(
            organization=self.request.organization,
            created_by=self.request.user,
        )
        self._write_audit("rules_create", rule_set, "Création d’un barème légal")

    def perform_update(self, serializer):
        if self.get_object().verified:
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Un barème vérifié est immuable. Créez une nouvelle version.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.verified:
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Un barème vérifié ne peut pas être supprimé.")
        super().perform_destroy(instance)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def verify(self, request, pk=None):
        rule_set = JurisdictionRuleSet.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if rule_set.verified:
            return Response({"detail": "Ce barème est déjà vérifié."}, status=400)
        Organization.objects.select_for_update().get(pk=self.request.organization.pk)
        if (
            rule_set.country_code != self.request.organization.country_code
            or rule_set.tax_regime != self.request.organization.tax_regime
        ):
            return Response(
                {"detail": "Le pays et le régime du barème doivent correspondre à la société."},
                status=400,
            )
        overlaps = JurisdictionRuleSet.objects.filter(
            organization=self.request.organization,
            country_code=rule_set.country_code,
            tax_regime=rule_set.tax_regime,
            verified=True,
        ).exclude(pk=rule_set.pk).filter(
            Q(effective_to__isnull=True)
            | Q(effective_to__gte=rule_set.effective_from)
        )
        if rule_set.effective_to:
            overlaps = overlaps.filter(effective_from__lte=rule_set.effective_to)
        if overlaps.exists():
            return Response(
                {"detail": "Cette période chevauche un autre barème vérifié du même régime."},
                status=400,
            )
        rule_set.verified = True
        rule_set.verified_by = request.user
        rule_set.verified_at = timezone.now()
        rule_set.save(update_fields=["verified", "verified_by", "verified_at"])
        self._write_audit("rules_verify", rule_set, "Vérification d’un barème légal")
        return Response(self.get_serializer(rule_set).data)


class AccountingJournalViewSet(OrganizationScopedViewSet):
    serializer_class = AccountingJournalSerializer
    search_fields = ["code", "name"]
    ordering_fields = ["code", "name"]


class PayrollRunViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = PayrollRunSerializer
    permission_classes = [
        IsAuthenticated, HasOrganizationMembership, OrganizationRolePermission
    ]
    pagination_class = ERPPagePagination
    ordering_fields = ["period_start", "period_end", "created_at"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.request.organization = _organization_for_request(request)

    def get_queryset(self):
        return PayrollRun.objects.filter(
            organization=self.request.organization
        ).select_related("created_by", "approved_by").prefetch_related(
            "payslips__employee"
        )

    @transaction.atomic
    def perform_create(self, serializer):
        run = serializer.save(
            organization=self.request.organization, created_by=self.request.user
        )
        ActivityLog.objects.create(
            organization=self.request.organization,
            actor=self.request.user,
            action="payroll_create",
            object_type="dashboard.PayrollRun",
            object_id=str(run.pk),
            summary=f"Préparation de la paie {run.period_start}–{run.period_end}",
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def approve(self, request, pk=None):
        run = PayrollRun.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if run.status != PayrollRun.Status.DRAFT or not run.payslips.exists():
            return Response(
                {"detail": "Seule une paie brouillon contenant des bulletins peut être validée."},
                status=400,
            )
        run.status = PayrollRun.Status.APPROVED
        run.approved_by = request.user
        run.approved_at = timezone.now()
        run.save(update_fields=["status", "approved_by", "approved_at"])
        ActivityLog.objects.create(
            organization=self.request.organization,
            actor=request.user,
            action="payroll_approve",
            object_type="dashboard.PayrollRun",
            object_id=str(run.pk),
            summary=f"Validation de la paie {run.period_start}–{run.period_end}",
            ip_address=request.META.get("REMOTE_ADDR"),
        )
        return Response(self.get_serializer(run).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def mark_paid(self, request, pk=None):
        run = PayrollRun.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if run.status != PayrollRun.Status.APPROVED:
            return Response(
                {"detail": "Seule une paie validée peut être marquée comme payée."},
                status=400,
            )
        run.status = PayrollRun.Status.PAID
        run.paid_at = timezone.now()
        run.save(update_fields=["status", "paid_at"])
        ActivityLog.objects.create(
            organization=self.request.organization,
            actor=request.user,
            action="payroll_paid",
            object_type="dashboard.PayrollRun",
            object_id=str(run.pk),
            summary=f"Paiement de la paie {run.period_start}–{run.period_end}",
            ip_address=request.META.get("REMOTE_ADDR"),
        )
        return Response(self.get_serializer(run).data)


class TaxDeclarationViewSet(OrganizationScopedViewSet):
    serializer_class = TaxDeclarationSerializer
    search_fields = ["tax_type", "reference"]
    ordering_fields = ["due_date", "period_start", "created_at", "status"]

    def perform_create(self, serializer):
        instance = serializer.save(
            organization=self.request.organization,
            created_by=self.request.user,
            currency=self.request.organization.default_currency,
        )
        self._write_audit("tax_create", instance, "Création de déclaration fiscale")

    def perform_update(self, serializer):
        if self.get_object().status != TaxDeclaration.Status.DRAFT:
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Une déclaration transmise ou payée ne peut plus être modifiée.")
        super().perform_update(serializer)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def file(self, request, pk=None):
        declaration = TaxDeclaration.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if declaration.status != TaxDeclaration.Status.DRAFT:
            return Response({"detail": "Seule une déclaration brouillon peut être transmise."}, status=400)
        external_reference = request.data.get("external_reference")
        confirmed = request.data.get("confirm_external_filing")
        if not isinstance(external_reference, str) or not external_reference.strip():
            return Response(
                {"external_reference": ["La référence officielle du dépôt est obligatoire."]},
                status=400,
            )
        if confirmed is not True:
            return Response(
                {"detail": "Confirmez que le dépôt a été effectué sur le portail officiel."},
                status=400,
            )
        declaration.status = TaxDeclaration.Status.FILED
        declaration.reference = external_reference.strip()[:100]
        declaration.filed_at = timezone.now()
        declaration.save(update_fields=["status", "reference", "filed_at"])
        self._write_audit("tax_file", declaration, "Enregistrement du dépôt fiscal externe confirmé")
        return Response(self.get_serializer(declaration).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def mark_paid(self, request, pk=None):
        declaration = TaxDeclaration.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if declaration.status != TaxDeclaration.Status.FILED:
            return Response({"detail": "Seule une déclaration transmise peut être payée."}, status=400)
        declaration.status = TaxDeclaration.Status.PAID
        declaration.paid_at = timezone.now()
        declaration.save(update_fields=["status", "paid_at"])
        self._write_audit("tax_paid", declaration, "Paiement de déclaration fiscale")
        return Response(self.get_serializer(declaration).data)


class EquipmentViewSet(OrganizationScopedViewSet):
    serializer_class = EquipmentSerializer
    search_fields = ["code", "name", "location"]
    ordering_fields = ["code", "name", "status", "acquired_at"]


class MaintenanceWorkOrderViewSet(OrganizationScopedViewSet):
    serializer_class = MaintenanceWorkOrderSerializer
    search_fields = ["title", "description", "equipment__code", "equipment__name"]
    ordering_fields = ["scheduled_at", "created_at", "status", "work_type"]

    def get_queryset(self):
        return super().get_queryset().select_related("equipment", "created_by")

    def perform_create(self, serializer):
        work_order = serializer.save(
            organization=self.request.organization, created_by=self.request.user
        )
        self._write_audit("maintenance_create", work_order, "Création d’intervention")

    def perform_update(self, serializer):
        if self.get_object().status != MaintenanceWorkOrder.Status.OPEN:
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Seule une intervention à planifier peut être modifiée.")
        super().perform_update(serializer)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def start(self, request, pk=None):
        work_order = MaintenanceWorkOrder.objects.select_for_update().select_related(
            "equipment"
        ).get(pk=self.get_object().pk, organization=self.request.organization)
        if work_order.status != MaintenanceWorkOrder.Status.OPEN:
            return Response({"detail": "Seule une intervention planifiée peut démarrer."}, status=400)
        equipment = Equipment.objects.select_for_update().get(pk=work_order.equipment_id)
        if equipment.status == Equipment.Status.MAINTENANCE:
            return Response({"detail": "Une intervention est déjà en cours sur cet équipement."}, status=400)
        if equipment.status == Equipment.Status.RETIRED:
            return Response({"detail": "Un équipement retiré ne peut pas être maintenu."}, status=400)
        work_order.status = MaintenanceWorkOrder.Status.IN_PROGRESS
        work_order.save(update_fields=["status"])
        equipment.status = Equipment.Status.MAINTENANCE
        equipment.save(update_fields=["status"])
        self._write_audit("maintenance_start", work_order, "Démarrage d’intervention")
        return Response(self.get_serializer(work_order).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def complete(self, request, pk=None):
        work_order = MaintenanceWorkOrder.objects.select_for_update().select_related(
            "equipment"
        ).get(pk=self.get_object().pk, organization=self.request.organization)
        if work_order.status != MaintenanceWorkOrder.Status.IN_PROGRESS:
            return Response({"detail": "Seule une intervention en cours peut être terminée."}, status=400)
        if "cost" in request.data:
            from rest_framework import serializers

            cost_field = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0)
            work_order.cost = cost_field.run_validation(request.data["cost"])
        work_order.status = MaintenanceWorkOrder.Status.COMPLETED
        work_order.completed_at = timezone.now()
        work_order.save(update_fields=["status", "completed_at", "cost"])
        equipment = Equipment.objects.select_for_update().get(pk=work_order.equipment_id)
        if equipment.status != Equipment.Status.RETIRED:
            equipment.status = Equipment.Status.ACTIVE
            equipment.save(update_fields=["status"])
        self._write_audit("maintenance_complete", work_order, "Clôture d’intervention")
        return Response(self.get_serializer(work_order).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, pk=None):
        work_order = MaintenanceWorkOrder.objects.select_for_update().select_related(
            "equipment"
        ).get(pk=self.get_object().pk, organization=self.request.organization)
        if work_order.status not in (
            MaintenanceWorkOrder.Status.OPEN, MaintenanceWorkOrder.Status.IN_PROGRESS
        ):
            return Response({"detail": "Cette intervention ne peut plus être annulée."}, status=400)
        work_order.status = MaintenanceWorkOrder.Status.CANCELLED
        work_order.save(update_fields=["status"])
        equipment = Equipment.objects.select_for_update().get(pk=work_order.equipment_id)
        if equipment.status == Equipment.Status.MAINTENANCE:
            equipment.status = Equipment.Status.ACTIVE
            equipment.save(update_fields=["status"])
        self._write_audit("maintenance_cancel", work_order, "Annulation d’intervention")
        return Response(self.get_serializer(work_order).data)


class BillOfMaterialsViewSet(OrganizationScopedViewSet):
    serializer_class = BillOfMaterialsSerializer
    search_fields = ["code", "name", "product__code", "product__designation"]
    ordering_fields = ["code", "name", "created_at"]

    def get_queryset(self):
        return super().get_queryset().select_related("product").prefetch_related(
            "lines__component"
        )

    def perform_create(self, serializer):
        bill = serializer.save(organization=self.request.organization)
        self._write_audit("production_bom_create", bill, "Création de nomenclature")

    @transaction.atomic
    def perform_update(self, serializer):
        bill = BillOfMaterials.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        serializer.instance = bill
        if bill.production_orders.exists():
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                "Une nomenclature utilisée en production est immuable."
            )
        super().perform_update(serializer)

    @transaction.atomic
    def perform_destroy(self, instance):
        bill = BillOfMaterials.objects.select_for_update().get(
            pk=instance.pk, organization=self.request.organization
        )
        if bill.production_orders.exists():
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                "Une nomenclature utilisée en production ne peut pas être supprimée."
            )
        super().perform_destroy(bill)


class ProductionOrderViewSet(OrganizationScopedViewSet):
    serializer_class = ProductionOrderSerializer
    search_fields = ["reference", "bill_of_materials__code", "bill_of_materials__product__designation"]
    ordering_fields = ["reference", "created_at", "status"]

    def get_queryset(self):
        return super().get_queryset().select_related(
            "bill_of_materials", "bill_of_materials__product", "created_by"
        )

    @transaction.atomic
    def perform_create(self, serializer):
        bill = BillOfMaterials.objects.select_for_update().get(
            pk=serializer.validated_data["bill_of_materials"].pk,
            organization=self.request.organization,
            is_active=True,
        )
        serializer.validated_data["bill_of_materials"] = bill
        order = serializer.save(
            organization=self.request.organization, created_by=self.request.user
        )
        self._write_audit("production_create", order, "Création d’ordre de fabrication")

    def perform_update(self, serializer):
        if self.get_object().status != ProductionOrder.Status.PLANNED:
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Seul un ordre planifié peut être modifié.")
        super().perform_update(serializer)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def start(self, request, pk=None):
        order = ProductionOrder.objects.select_for_update().select_related(
            "bill_of_materials"
        ).get(pk=self.get_object().pk, organization=self.request.organization)
        if order.status != ProductionOrder.Status.PLANNED:
            return Response({"detail": "Seul un ordre planifié peut démarrer."}, status=400)

        product_ids = {
            order.bill_of_materials.product_id,
            *(int(line["product_id"]) for line in order.component_snapshot),
        }
        products = {
            product.pk: product
            for product in Produit.objects.select_for_update()
            .filter(organization=self.request.organization, pk__in=product_ids)
            .order_by("pk")
        }
        if set(products) != product_ids:
            return Response(
                {"detail": "Une matière ou un produit fini n’appartient plus à cette société."},
                status=400,
            )
        required = []
        for component in order.component_snapshot:
            amount = (
                Decimal(component["quantity_per_unit"]) * order.quantity
            ).quantize(Decimal("0.001"))
            product = products[int(component["product_id"])]
            if amount <= 0 or product.stock_actuel < amount:
                return Response(
                    {
                        "detail": (
                            f"Stock insuffisant pour {product.code} : "
                            f"{product.stock_actuel} disponible, {amount} requis."
                        )
                    },
                    status=400,
                )
            required.append((product, amount))

        for product, amount in required:
            product.stock_actuel -= amount
            product.save(update_fields=["stock_actuel"])
            StockMovement.objects.create(
                organization=self.request.organization,
                product=product,
                movement_type=StockMovement.MovementType.OUT,
                quantity=amount,
                reference=order.reference,
                note=f"Consommation de production {order.reference}",
                created_by=request.user,
            )
        order.status = ProductionOrder.Status.IN_PROGRESS
        order.started_at = timezone.now()
        order.save(update_fields=["status", "started_at"])
        self._write_audit("production_start", order, "Démarrage de fabrication")
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def complete(self, request, pk=None):
        order = ProductionOrder.objects.select_for_update().select_related(
            "bill_of_materials"
        ).get(pk=self.get_object().pk, organization=self.request.organization)
        if order.status != ProductionOrder.Status.IN_PROGRESS:
            return Response(
                {"detail": "Seul un ordre en cours peut être terminé."}, status=400
            )
        product = Produit.objects.select_for_update().get(
            pk=order.bill_of_materials.product_id,
            organization=self.request.organization,
        )
        product.stock_actuel += order.quantity
        product.save(update_fields=["stock_actuel"])
        StockMovement.objects.create(
            organization=self.request.organization,
            product=product,
            movement_type=StockMovement.MovementType.IN,
            quantity=order.quantity,
            reference=order.reference,
            note=f"Produit fini {order.reference}",
            created_by=request.user,
        )
        order.status = ProductionOrder.Status.COMPLETED
        order.completed_at = timezone.now()
        order.save(update_fields=["status", "completed_at"])
        self._write_audit("production_complete", order, "Fabrication terminée")
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, pk=None):
        order = ProductionOrder.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if order.status != ProductionOrder.Status.PLANNED:
            return Response(
                {"detail": "Seul un ordre planifié, sans matière consommée, peut être annulé."},
                status=400,
            )
        order.status = ProductionOrder.Status.CANCELLED
        order.save(update_fields=["status"])
        self._write_audit("production_cancel", order, "Annulation d’ordre de fabrication")
        return Response(self.get_serializer(order).data)


class RecruitmentApplicationViewSet(OrganizationScopedViewSet):
    serializer_class = RecruitmentApplicationSerializer
    search_fields = ["position", "first_name", "last_name", "email"]
    ordering_fields = ["created_at", "status", "position"]

    def perform_create(self, serializer):
        application = serializer.save(organization=self.request.organization)
        self._write_audit("recruitment_create", application, "Réception de candidature")

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def update_status(self, request, pk=None):
        application = RecruitmentApplication.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        transitions = {
            RecruitmentApplication.Status.RECEIVED: {
                RecruitmentApplication.Status.SCREENING,
                RecruitmentApplication.Status.REJECTED,
            },
            RecruitmentApplication.Status.SCREENING: {
                RecruitmentApplication.Status.INTERVIEW,
                RecruitmentApplication.Status.REJECTED,
            },
            RecruitmentApplication.Status.INTERVIEW: {
                RecruitmentApplication.Status.OFFERED,
                RecruitmentApplication.Status.REJECTED,
            },
            RecruitmentApplication.Status.OFFERED: {
                RecruitmentApplication.Status.REJECTED,
            },
        }
        next_status = request.data.get("status")
        if next_status not in transitions.get(application.status, set()):
            return Response(
                {"detail": "Cette transition de candidature n’est pas autorisée."},
                status=400,
            )
        application.status = next_status
        application.save(update_fields=["status"])
        self._write_audit("recruitment_status", application, "Mise à jour de candidature")
        return Response(self.get_serializer(application).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def hire(self, request, pk=None):
        application = RecruitmentApplication.objects.select_for_update().get(
            pk=self.get_object().pk, organization=self.request.organization
        )
        if application.status != RecruitmentApplication.Status.OFFERED:
            return Response(
                {"detail": "Seule une candidature avec une offre peut être embauchée."},
                status=400,
            )
        matricule = request.data.get("matricule")
        if not isinstance(matricule, str) or not matricule.strip():
            return Response({"matricule": ["Ce champ est obligatoire."]}, status=400)
        matricule = matricule.strip()
        if Employe.objects.filter(
            organization=self.request.organization, matricule=matricule
        ).exists():
            return Response({"matricule": ["Ce matricule existe déjà."]}, status=400)
        employee = Employe.objects.create(
            organization=self.request.organization,
            matricule=matricule,
            nom=application.last_name,
            prenom=application.first_name,
            fonction=application.position,
            email=application.email,
            telephone=application.phone,
            hire_date=timezone.localdate(),
            is_active=True,
        )
        application.employee = employee
        application.status = RecruitmentApplication.Status.HIRED
        application.save(update_fields=["employee", "status"])
        self._write_audit("recruitment_hire", application, "Candidature convertie en employé")
        return Response(self.get_serializer(application).data)


def _organization_for_request(request):
    memberships = OrganizationMembership.objects.filter(
        user=request.user, is_active=True
    ).select_related("organization")
    requested_id = request.headers.get("X-Organization-ID")
    membership = (
        memberships.filter(organization_id=requested_id).first()
        if requested_id
        else memberships.order_by("joined_at").first()
    )
    if membership is None:
        raise PermissionDenied("Vous n’avez pas accès à cette société.")
    return membership.organization
