from rest_framework.viewsets import ModelViewSet

from .models import Produit
from .serializers import ProduitSerializer


class ProduitViewSet(
    ModelViewSet
):

    queryset = Produit.objects.all()
    serializer_class = ProduitSerializer