from django.contrib import admin
from django.urls import path, include

urlpatterns = [

    path(
        "admin/",
        admin.site.urls
    ),

    path(
        "api/administration/",
        include("apps.administration.urls")
    ),

    path(
        "api/clients/",
        include("apps.clients.urls")
    ),

    path(
        "api/fournisseurs/",
        include("apps.fournisseurs.urls")
    ),

    path(
        "api/stock/",
        include("apps.stock.urls")
    ),

    path(
        "api/achats/",
        include("apps.achats.urls")
    ),

    path(
        "api/ventes/",
        include("apps.ventes.urls")
    ),

    path(
        "api/rh/",
        include("apps.rh.urls")
    ),

    path(
        "api/finance/",
        include("apps.finance.urls")
    ),

    path(
        "api/comptabilite/",
        include("apps.comptabilite.urls")
    ),

    path(
        "api/production/",
        include("apps.production.urls")
    ),

    path(
        "api/maintenance/",
        include("apps.maintenance.urls")
    ),

    path(
        "api/reporting/",
        include("apps.reporting.urls")
    ),

    path(
        "api/ia/",
        include("apps.intelligence_artificielle.urls")
    ),

]