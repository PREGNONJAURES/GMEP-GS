from django.urls import path

from .views import DashboardStats

urlpatterns = [

    path(
        "dashboard/",
        DashboardStats.as_view(),
        name="dashboard-stats"
    )

]