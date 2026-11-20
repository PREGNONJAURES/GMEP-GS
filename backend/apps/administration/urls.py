from rest_framework.routers import DefaultRouter

from .views import (
    UtilisateurViewSet,
    RoleViewSet,
    PermissionViewSet
)

router = DefaultRouter()

router.register(
    r'utilisateurs',
    UtilisateurViewSet
)

router.register(
    r'roles',
    RoleViewSet
)

router.register(
    r'permissions',
    PermissionViewSet
)

urlpatterns = router.urls