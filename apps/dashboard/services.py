from django.db.models import Sum

from .models import Client, CommandeVente, Employe, Produit


class DashboardService:
    @staticmethod
    def chiffre_affaires(organization):
        total = CommandeVente.objects.filter(
            organization=organization,
            status__in=["confirmed", "invoiced", "paid"],
        ).aggregate(total=Sum("montant"))["total"]
        return total or 0

    @staticmethod
    def get_dashboard_kpis(organization):
        return {
            "clients": Client.objects.filter(
                organization=organization, is_active=True
            ).count(),
            "produits": Produit.objects.filter(
                organization=organization, is_active=True
            ).count(),
            "commandes": CommandeVente.objects.filter(
                organization=organization
            ).count(),
            "employes": Employe.objects.filter(
                organization=organization, is_active=True
            ).count(),
            "revenus": str(DashboardService.chiffre_affaires(organization)),
        }
