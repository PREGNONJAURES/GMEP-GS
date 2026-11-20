from rest_framework.routers import DefaultRouter

from .views import (

    ProduitViewSet,

    CategorieViewSet,

    EntrepotViewSet,

    MouvementStockViewSet

)

router = DefaultRouter()

router.register(
    r'produits',
    ProduitViewSet
)

router.register(
    r'categories',
    CategorieViewSet
)

router.register(
    r'entrepots',
    EntrepotViewSet
)

router.register(
    r'mouvements',
    MouvementStockViewSet
)

urlpatterns = router.urls