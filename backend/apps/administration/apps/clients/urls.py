from rest_framework.routers import DefaultRouter

from .views import (
    ClientViewSet,
    ContactClientViewSet
)

router = DefaultRouter()

router.register(
    r'clients',
    ClientViewSet
)

router.register(
    r'contacts',
    ContactClientViewSet
)

urlpatterns = router.urls