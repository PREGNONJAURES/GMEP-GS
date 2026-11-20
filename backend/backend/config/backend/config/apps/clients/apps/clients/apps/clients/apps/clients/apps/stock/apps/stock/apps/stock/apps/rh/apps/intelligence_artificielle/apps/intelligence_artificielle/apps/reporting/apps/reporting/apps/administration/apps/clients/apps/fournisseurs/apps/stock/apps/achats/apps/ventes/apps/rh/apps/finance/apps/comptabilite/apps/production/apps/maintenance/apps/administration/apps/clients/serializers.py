from rest_framework import serializers

from .models import (
    Client,
    ContactClient
)


class ContactClientSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = ContactClient

        fields = "__all__"


class ClientSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = Client

        fields = "__all__"