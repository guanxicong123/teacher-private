from django.urls import include, path, re_path

from config import views

urlpatterns = [
    path("api/health/", views.health),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/", include("apps.classes.urls")),
    re_path(r"^(?P<route>.*)$", views.spa),
]
