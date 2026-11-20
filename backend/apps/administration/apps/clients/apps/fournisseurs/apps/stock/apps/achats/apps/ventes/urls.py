from rest_framework.routers import DefaultRouter

from .views import (

    CommandeVenteViewSet,

    LigneVenteViewSet

)

router = DefaultRouter()

router.register(
    r'commandes',
    CommandeVenteViewSet
)

router.register(
    r'lignes',
    LigneVenteViewSet
)

urlpatterns = router.urls