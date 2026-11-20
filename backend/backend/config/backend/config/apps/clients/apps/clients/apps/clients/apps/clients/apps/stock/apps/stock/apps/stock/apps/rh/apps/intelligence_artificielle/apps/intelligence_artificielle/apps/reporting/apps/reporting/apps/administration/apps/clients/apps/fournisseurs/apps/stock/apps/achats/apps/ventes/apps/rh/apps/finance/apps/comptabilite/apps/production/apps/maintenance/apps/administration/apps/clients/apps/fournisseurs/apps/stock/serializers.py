from rest_framework import serializers

from .models import (
    Produit,
    Categorie,
    Entrepot,
    MouvementStock
)


class CategorieSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = Categorie

        fields = "__all__"


class ProduitSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = Produit

        fields = "__all__"


class EntrepotSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = Entrepot

        fields = "__all__"


class MouvementStockSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = MouvementStock

        fields = "__all__"