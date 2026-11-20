from django.urls import path

from .views import (

    DashboardStats,

    KPIGlobalView,

    RapportPDFView

)

urlpatterns = [

    path(
        "dashboard/",
        DashboardStats.as_view()
    ),

    path(
        "kpis/",
        KPIGlobalView.as_view()
    ),

    path(
        "pdf/",
        RapportPDFView.as_view()
    )

]