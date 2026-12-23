from django.urls import path

from .views import StudentViewSet

collection = StudentViewSet.as_view({"get": "list", "post": "create"})
detail = StudentViewSet.as_view(
    {"get": "retrieve", "patch": "partial_update", "delete": "destroy"}
)

urlpatterns = [
    path("", collection, name="student-list"),
    path("<uuid:pk>/", detail, name="student-detail"),
]
