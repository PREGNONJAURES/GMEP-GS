from django.db import models


class Departement(models.Model):

    nom = models.CharField(
        max_length=100
    )

    def __str__(self):
        return self.nom


class Employe(models.Model):

    matricule = models.CharField(
        max_length=50
    )

    nom = models.CharField(
        max_length=100
    )

    prenom = models.CharField(
        max_length=100
    )

    fonction = models.CharField(
        max_length=150
    )

    salaire_base = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    departement = models.ForeignKey(
        Departement,
        on_delete=models.SET_NULL,
        null=True
    )


class Conge(models.Model):

    employe = models.ForeignKey(
        Employe,
        on_delete=models.CASCADE
    )

    date_debut = models.DateField()

    date_fin = models.DateField()

    statut = models.CharField(
        max_length=50
    )