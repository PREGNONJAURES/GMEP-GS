from django.db import models

from apps.fournisseurs.models import Fournisseur
from apps.stock.models import Produit


class CommandeAchat(models.Model):

    fournisseur = models.ForeignKey(
        Fournisseur,
        on_delete=models.CASCADE
    )

    date_commande = models.DateField()

    montant_total = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    statut = models.CharField(
        max_length=50
    )


class LigneAchat(models.Model):

    commande = models.ForeignKey(
        CommandeAchat,
        on_delete=models.CASCADE
    )

    produit = models.ForeignKey(
        Produit,
        on_delete=models.CASCADE
    )

    quantite = models.IntegerField()

    prix_unitaire = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )