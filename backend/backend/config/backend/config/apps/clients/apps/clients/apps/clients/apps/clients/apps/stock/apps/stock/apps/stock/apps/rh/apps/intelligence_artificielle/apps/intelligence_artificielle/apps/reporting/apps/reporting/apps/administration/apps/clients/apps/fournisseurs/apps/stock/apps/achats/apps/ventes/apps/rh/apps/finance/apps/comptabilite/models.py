from django.db import models


class CompteComptable(models.Model):

    numero_compte = models.CharField(
        max_length=20
    )

    libelle = models.CharField(
        max_length=255
    )

    type_compte = models.CharField(
        max_length=50
    )


class EcritureComptable(models.Model):

    date_ecriture = models.DateField()

    compte_debit = models.CharField(
        max_length=20
    )

    compte_credit = models.CharField(
        max_length=20
    )

    montant = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    libelle = models.TextField()