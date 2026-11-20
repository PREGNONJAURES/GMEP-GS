from rest_framework.viewsets import ModelViewSet

from .models import (
    Produit,
    Categorie,
    Entrepot,
    MouvementStock
)

from .serializers import (
    ProduitSerializer,
    CategorieSerializer,
    EntrepotSerializer,
    MouvementStockSerializer
)


class ProduitViewSet(ModelViewSet):

    queryset = Produit.objects.all()

    serializer_class = ProduitSerializer


class CategorieViewSet(ModelViewSet):

    queryset = Categorie.objects.all()

    serializer_class = CategorieSerializer


class EntrepotViewSet(ModelViewSet):

    queryset = Entrepot.objects.all()

    serializer_class = EntrepotSerializer


class MouvementStockViewSet(ModelViewSet):

    queryset = MouvementStock.objects.all()

    serializer_class = MouvementStockSerializer