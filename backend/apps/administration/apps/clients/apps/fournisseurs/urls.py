from rest_framework.routers import DefaultRouter

from .views import (
    FournisseurViewSet
)

router = DefaultRouter()

router.register(
    r'fournisseurs',
    FournisseurViewSet
)

urlpatterns = router.urls