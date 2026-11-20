from django.urls import path

from .views import (

    AIView,

    AIAnalyseView,

    AISuggestionView

)

urlpatterns = [

    path(
        "chat/",
        AIView.as_view()
    ),

    path(
        "analyse/",
        AIAnalyseView.as_view()
    ),

    path(
        "suggestions/",
        AISuggestionView.as_view()
    )

]