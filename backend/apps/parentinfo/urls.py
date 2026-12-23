from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import (
    ParentCollectionBatchViewSet,
    ParentCollectionResponseImport,
    ParentCollectionResponseView,
)


router = SimpleRouter()
router.register("", ParentCollectionBatchViewSet, basename="parent-collection")

urlpatterns = router.urls + [
    path(
        "<uuid:batch_id>/responses/",
        ParentCollectionResponseView.as_view(),
        name="parent-collection-response-list",
    ),
    path(
        "<uuid:batch_id>/responses/import/",
        ParentCollectionResponseImport.as_view(),
        name="parent-collection-response-import",
    ),
    path(
        "<uuid:batch_id>/responses/<uuid:student_id>/",
        ParentCollectionResponseView.as_view(),
        name="parent-collection-response-detail",
    ),
]
