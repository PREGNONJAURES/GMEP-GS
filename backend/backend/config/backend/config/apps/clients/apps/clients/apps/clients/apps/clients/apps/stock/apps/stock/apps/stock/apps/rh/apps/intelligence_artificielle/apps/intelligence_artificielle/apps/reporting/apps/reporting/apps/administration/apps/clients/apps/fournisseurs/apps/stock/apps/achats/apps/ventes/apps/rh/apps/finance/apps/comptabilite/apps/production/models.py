from django.db import models
from apps.stock.models import Produit


class OrdreFabrication(models.Model):

    produit = models.ForeignKey(
        Produit,
        on_delete=models.CASCADE
    )

    quantite = models.IntegerField()

    date_lancement = models.DateField()

    date_fin = models.DateField(
        null=True,
        blank=True
    )

    statut = models.CharField(
        max_length=50
    )