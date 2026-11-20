from django.db import models

from apps.clients.models import Client
from apps.stock.models import Produit


class CommandeVente(models.Model):

    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE
    )

    date_commande = models.DateField()

    montant = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    statut = models.CharField(
        max_length=50
    )


class LigneVente(models.Model):

    commande = models.ForeignKey(
        CommandeVente,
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