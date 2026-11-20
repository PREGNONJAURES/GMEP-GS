from rest_framework.viewsets import ModelViewSet

from .models import (
    Client,
    ContactClient
)

from .serializers import (
    ClientSerializer,
    ContactClientSerializer
)


class ClientViewSet(
    ModelViewSet
):

    queryset = Client.objects.all()

    serializer_class = ClientSerializer


class ContactClientViewSet(
    ModelViewSet
):

    queryset = ContactClient.objects.all()

    serializer_class = ContactClientSerializer