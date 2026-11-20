from django.db import models


class Produit(models.Model):

    code = models.CharField(
        max_length=50,
        unique=True
    )

    designation = models.CharField(
        max_length=255
    )

    prix_achat = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    prix_vente = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    stock_actuel = models.IntegerField(
        default=0
    )

    stock_minimum = models.IntegerField(
        default=0
    )

    def __str__(self):
        return self.designation