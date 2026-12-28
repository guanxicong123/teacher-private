from django.urls import include, path, re_path

from config import views

urlpatterns = [
    path("api/health/", views.health),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/classes/<uuid:class_id>/excel/", include("apps.documents.urls")),
    path("api/classes/<uuid:class_id>/", include("apps.events.urls")),
    path(
        "api/classes/<uuid:class_id>/parent-collections/",
        include("apps.parentinfo.urls"),
    ),
    path(
        "api/classes/<uuid:class_id>/class-affairs/",
        include("apps.classaffairs.urls"),
    ),
    path(
        "api/classes/<uuid:class_id>/students/",
        include("apps.students.urls"),
    ),
    path("api/", include("apps.classes.urls")),
    re_path(r"^(?P<route>.*)$", views.spa),
]
