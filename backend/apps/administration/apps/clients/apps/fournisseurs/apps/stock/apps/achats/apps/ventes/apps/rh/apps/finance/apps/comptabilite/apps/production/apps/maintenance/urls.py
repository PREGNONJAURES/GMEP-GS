from rest_framework.routers import DefaultRouter

from .views import (

    EquipementViewSet,

    InterventionViewSet,

    MaintenancePreventiveViewSet,

    MaintenanceCorrectiveViewSet,

    PieceDetacheeViewSet,

    PlanningMaintenanceViewSet,

    HistoriqueMaintenanceViewSet,

    CoutMaintenanceViewSet

)

router = DefaultRouter()

router.register(
    r'equipements',
    EquipementViewSet
)

router.register(
    r'interventions',
    InterventionViewSet
)

router.register(
    r'preventives',
    MaintenancePreventiveViewSet
)

router.register(
    r'correctives',
    MaintenanceCorrectiveViewSet
)

router.register(
    r'pieces',
    PieceDetacheeViewSet
)

router.register(
    r'planning',
    PlanningMaintenanceViewSet
)

router.register(
    r'historique',
    HistoriqueMaintenanceViewSet
)

router.register(
    r'couts',
    CoutMaintenanceViewSet
)

urlpatterns = router.urls