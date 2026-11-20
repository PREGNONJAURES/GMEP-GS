from rest_framework.routers import DefaultRouter

from .views import (

    CompteComptableViewSet,

    EcritureComptableViewSet

)

router = DefaultRouter()

router.register(
    r'comptes',
    CompteComptableViewSet
)

router.register(
    r'ecritures',
    EcritureComptableViewSet
)

urlpatterns = router.urls