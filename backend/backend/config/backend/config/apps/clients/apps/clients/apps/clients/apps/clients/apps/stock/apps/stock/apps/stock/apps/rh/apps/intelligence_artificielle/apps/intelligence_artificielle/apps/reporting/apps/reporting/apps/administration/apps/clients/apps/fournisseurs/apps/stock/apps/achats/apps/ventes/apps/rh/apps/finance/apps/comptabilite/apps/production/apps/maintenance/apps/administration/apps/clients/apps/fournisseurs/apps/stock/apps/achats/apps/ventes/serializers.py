from rest_framework import serializers

from .models import (
    CommandeVente,
    LigneVente
)


class LigneVenteSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = LigneVente

        fields = "__all__"


class CommandeVenteSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = CommandeVente

        fields = "__all__"