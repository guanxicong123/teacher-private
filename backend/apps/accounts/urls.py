from django.urls import path

from .views import LoginView, LogoutView, PasswordChangeView, SessionView

urlpatterns = [
    path("session/", SessionView.as_view()),
    path("login/", LoginView.as_view()),
    path("logout/", LogoutView.as_view()),
    path("password/", PasswordChangeView.as_view()),
]
