from django.db import models


class Client(models.Model):

    code_client = models.CharField(
        max_length=50,
        unique=True
    )

    raison_sociale = models.CharField(
        max_length=255
    )

    telephone = models.CharField(
        max_length=50
    )

    email = models.EmailField()

    adresse = models.TextField()

    date_creation = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.raison_sociale