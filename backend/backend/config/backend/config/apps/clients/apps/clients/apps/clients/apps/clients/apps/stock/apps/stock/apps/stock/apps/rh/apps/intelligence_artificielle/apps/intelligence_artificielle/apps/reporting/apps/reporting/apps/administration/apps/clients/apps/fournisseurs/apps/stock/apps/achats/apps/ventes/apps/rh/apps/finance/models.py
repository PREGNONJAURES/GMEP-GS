from django.db import models


class Banque(models.Model):

    nom = models.CharField(
        max_length=100
    )

    def __str__(self):
        return self.nom


class CompteBancaire(models.Model):

    banque = models.ForeignKey(
        Banque,
        on_delete=models.CASCADE
    )

    numero_compte = models.CharField(
        max_length=100
    )

    solde = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )


class MouvementBancaire(models.Model):

    compte = models.ForeignKey(
        CompteBancaire,
        on_delete=models.CASCADE
    )

    type_operation = models.CharField(
        max_length=50
    )

    montant = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    date_operation = models.DateField()