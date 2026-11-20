from django.db import models


class Client(models.Model):

    code_client = models.CharField(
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

    ville = models.CharField(
        max_length=100
    )

    pays = models.CharField(
        max_length=100
    )

    statut = models.CharField(
        max_length=50
    )

    date_creation = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.raison_sociale


class ContactClient(models.Model):

    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE
    )

    nom = models.CharField(
        max_length=150
    )

    fonction = models.CharField(
        max_length=100
    )

    telephone = models.CharField(
        max_length=50
    )

    email = models.EmailField()