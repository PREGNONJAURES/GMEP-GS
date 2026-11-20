from rest_framework.routers import DefaultRouter

from .views import (

    DepartementViewSet,

    EmployeViewSet,

    CongeViewSet

)

router = DefaultRouter()

router.register(
    r'departements',
    DepartementViewSet
)

router.register(
    r'employes',
    EmployeViewSet
)

router.register(
    r'conges',
    CongeViewSet
)

urlpatterns = router.urls