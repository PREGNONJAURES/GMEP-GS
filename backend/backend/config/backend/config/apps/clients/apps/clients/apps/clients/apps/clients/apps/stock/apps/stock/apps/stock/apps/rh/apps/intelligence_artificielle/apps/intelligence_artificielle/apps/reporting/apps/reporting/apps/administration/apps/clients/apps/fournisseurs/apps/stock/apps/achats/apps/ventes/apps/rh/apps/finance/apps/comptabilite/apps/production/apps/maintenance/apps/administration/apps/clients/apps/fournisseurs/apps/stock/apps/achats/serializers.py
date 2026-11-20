from rest_framework import serializers

from .models import (
    CommandeAchat,
    LigneAchat
)


class LigneAchatSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = LigneAchat

        fields = "__all__"


class CommandeAchatSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = CommandeAchat

        fields = "__all__"