from django.urls import path

from .views import AIView

urlpatterns = [

    path(
        "chat/",
        AIView.as_view(),
        name="ai-chat"
    )

]