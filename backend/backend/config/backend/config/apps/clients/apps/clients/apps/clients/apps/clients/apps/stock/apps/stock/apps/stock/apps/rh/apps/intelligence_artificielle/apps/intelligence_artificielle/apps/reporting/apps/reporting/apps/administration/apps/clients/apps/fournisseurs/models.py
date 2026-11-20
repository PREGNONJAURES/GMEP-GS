from django.db import models


class Fournisseur(models.Model):

    code_fournisseur = models.CharField(
        max_length=30,
        unique=True
    )

    raison_sociale = models.CharField(
        max_length=200
    )

    adresse = models.TextField()

    telephone = models.CharField(
        max_length=50
    )

    email = models.EmailField()

    pays = models.CharField(
        max_length=100
    )

    def __str__(self):
        return self.raison_sociale