from django.db import models
from django.contrib.auth.models import User


class AuditConnexion(models.Model):

    utilisateur = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    adresse_ip = models.GenericIPAddressField()

    date_connexion = models.DateTimeField(
        auto_now_add=True
    )

    succes = models.BooleanField(
        default=True
    )

    navigateur = models.CharField(
        max_length=255,
        blank=True
    )

    def __str__(self):
        return f"{self.utilisateur.username}"