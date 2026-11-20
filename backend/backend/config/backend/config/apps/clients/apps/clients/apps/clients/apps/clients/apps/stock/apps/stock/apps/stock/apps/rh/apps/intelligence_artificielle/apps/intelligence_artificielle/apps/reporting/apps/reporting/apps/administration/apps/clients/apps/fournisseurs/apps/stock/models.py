from django.db import models


class Categorie(models.Model):

    nom = models.CharField(
        max_length=100
    )

    def __str__(self):
        return self.nom


class Produit(models.Model):

    code = models.CharField(
        max_length=50,
        unique=True
    )

    designation = models.CharField(
        max_length=255
    )

    categorie = models.ForeignKey(
        Categorie,
        on_delete=models.SET_NULL,
        null=True
    )

    prix_achat = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    prix_vente = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    unite = models.CharField(
        max_length=50
    )

    stock_minimum = models.IntegerField(
        default=0
    )

    stock_actuel = models.IntegerField(
        default=0
    )

    def __str__(self):
        return self.designation


class Entrepot(models.Model):

    nom = models.CharField(
        max_length=150
    )

    adresse = models.TextField()

    def __str__(self):
        return self.nom


class MouvementStock(models.Model):

    produit = models.ForeignKey(
        Produit,
        on_delete=models.CASCADE
    )

    entrepot = models.ForeignKey(
        Entrepot,
        on_delete=models.CASCADE
    )

    type_mouvement = models.CharField(
        max_length=50
    )

    quantite = models.IntegerField()

    date_operation = models.DateTimeField(
        auto_now_add=True
    )
