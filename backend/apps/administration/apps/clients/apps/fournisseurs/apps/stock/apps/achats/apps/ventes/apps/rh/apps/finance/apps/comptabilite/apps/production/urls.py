from rest_framework.routers import DefaultRouter

from .views import (
    OrdreFabricationViewSet
)

router = DefaultRouter()

router.register(
    r'ordres',
    OrdreFabricationViewSet
)

urlpatterns = router.urls