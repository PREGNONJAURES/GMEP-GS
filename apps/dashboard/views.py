from django.db.models import F
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .api import _active_organization, _role_denied
from .models import Produit
from .services import DashboardService


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def assistant(request):
    denied = _role_denied(request, {"admin", "director"})
    if denied:
        return denied
    organization = _active_organization(request)
    if organization is None:
        return Response(
            {"detail": "Aucun accès actif à une société."},
            status=status.HTTP_403_FORBIDDEN,
        )

    message = request.data.get("message")
    if not isinstance(message, str) or not message.strip():
        return Response(
            {"message": "Saisissez une question."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if len(message) > 2000:
        return Response(
            {"message": "La question ne peut pas dépasser 2 000 caractères."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    question = message.strip().casefold()
    if any(term in question for term in ("stock", "rupture", "produit")):
        low_stock = Produit.objects.filter(
            organization=organization,
            is_active=True,
            stock_actuel__lte=F("stock_minimum"),
        ).count()
        answer = f"{low_stock} produit(s) sont au niveau du stock minimum ou en dessous."
    else:
        kpis = DashboardService.get_dashboard_kpis(organization)
        answer = (
            f"Pour {organization.name}, le tableau de bord compte "
            f"{kpis['clients']} client(s), {kpis['produits']} produit(s), "
            f"{kpis['commandes']} commande(s) et {kpis['employes']} employé(s)."
        )
    return Response({"message": answer, "source": "données internes du tableau de bord"})
