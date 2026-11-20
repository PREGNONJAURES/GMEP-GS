from rest_framework.routers import DefaultRouter

from .views import (

    CommandeAchatViewSet,

    LigneAchatViewSet

)

router = DefaultRouter()

router.register(
    r'commandes',
    CommandeAchatViewSet
)

router.register(
    r'lignes',
    LigneAchatViewSet
)

urlpatterns = router.urls