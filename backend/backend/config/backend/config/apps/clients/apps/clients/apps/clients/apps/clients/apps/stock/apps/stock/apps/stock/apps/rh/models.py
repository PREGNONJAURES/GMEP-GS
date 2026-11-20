from django.db import models


class Employe(models.Model):

    matricule = models.CharField(
        max_length=50
    )

    nom = models.CharField(
        max_length=150
    )

    prenom = models.CharField(
        max_length=150
    )

    fonction = models.CharField(
        max_length=150
    )

    salaire_base = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    def __str__(self):
        return f"{self.nom} {self.prenom}"