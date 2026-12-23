from django.urls import path

from .views import LoginView, LogoutView, SessionView, SetupView

urlpatterns = [
    path("session/", SessionView.as_view()),
    path("setup/", SetupView.as_view()),
    path("login/", LoginView.as_view()),
    path("logout/", LogoutView.as_view()),
]
