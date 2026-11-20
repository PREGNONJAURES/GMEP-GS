from django.db import models


class Role(models.Model):

    nom = models.CharField(
        max_length=100,
        unique=True
    )

    description = models.TextField(
        blank=True,
        null=True
    )

    def __str__(self):
        return self.nom


class Permission(models.Model):

    nom = models.CharField(
        max_length=150,
        unique=True
    )

    description = models.TextField(
        blank=True,
        null=True
    )

    def __str__(self):
        return self.nom


class Utilisateur(models.Model):

    nom = models.CharField(max_length=100)

    prenom = models.CharField(max_length=100)

    email = models.EmailField(
        unique=True
    )

    telephone = models.CharField(
        max_length=50
    )

    login = models.CharField(
        max_length=100,
        unique=True
    )

    mot_de_passe = models.CharField(
        max_length=255
    )

    actif = models.BooleanField(
        default=True
    )

    date_creation = models.DateTimeField(
        auto_now_add=True
    )

    roles = models.ManyToManyField(
        Role
    )

    def __str__(self):
        return f"{self.nom} {self.prenom}"
