from rest_framework.routers import DefaultRouter

from .views import (

    BanqueViewSet,

    CompteBancaireViewSet,

    MouvementBancaireViewSet

)

router = DefaultRouter()

router.register(
    r'banques',
    BanqueViewSet
)

router.register(
    r'comptes',
    CompteBancaireViewSet
)

router.register(
    r'mouvements',
    MouvementBancaireViewSet
)

urlpatterns = router.urls