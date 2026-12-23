from django.urls import path
from rest_framework.routers import SimpleRouter

from .attachment_views import (
    EventAttachmentDetail,
    EventAttachmentDownload,
    EventAttachmentListCreate,
    EventAttachmentPreview,
    EventAttachmentReorder,
)
from .export_views import ClassExportView, EventExportView
from .views import (
    ClassTodoListView,
    EventNotificationDetail,
    EventNotificationListCreate,
    EventRecordDetail,
    EventRecordListCreate,
    EventTodoDetail,
    EventTodoListCreate,
    EventViewSet,
    StudentEventHistoryView,
)

router = SimpleRouter()
router.register("events", EventViewSet, basename="event")

urlpatterns = router.urls + [
    path(
        "events/<uuid:event_id>/attachments/",
        EventAttachmentListCreate.as_view(),
        name="event-attachment-list",
    ),
    path(
        "events/<uuid:event_id>/attachments/reorder/",
        EventAttachmentReorder.as_view(),
        name="event-attachment-reorder",
    ),
    path(
        "events/<uuid:event_id>/attachments/<uuid:attachment_id>/",
        EventAttachmentDetail.as_view(),
        name="event-attachment-detail",
    ),
    path(
        "events/<uuid:event_id>/attachments/<uuid:attachment_id>/preview/",
        EventAttachmentPreview.as_view(),
        name="event-attachment-preview",
    ),
    path(
        "events/<uuid:event_id>/attachments/<uuid:attachment_id>/download/",
        EventAttachmentDownload.as_view(),
        name="event-attachment-download",
    ),
    path(
        "events/<uuid:event_id>/exports/",
        EventExportView.as_view(),
        name="event-export",
    ),
    path("exports/", ClassExportView.as_view(), name="class-export"),
    path(
        "events/<uuid:event_id>/records/",
        EventRecordListCreate.as_view(),
        name="event-record-list",
    ),
    path(
        "events/<uuid:event_id>/records/<uuid:record_id>/",
        EventRecordDetail.as_view(),
        name="event-record-detail",
    ),
    path(
        "events/<uuid:event_id>/notifications/",
        EventNotificationListCreate.as_view(),
        name="event-notification-list",
    ),
    path(
        "events/<uuid:event_id>/notifications/<uuid:notification_id>/",
        EventNotificationDetail.as_view(),
        name="event-notification-detail",
    ),
    path(
        "events/<uuid:event_id>/todos/",
        EventTodoListCreate.as_view(),
        name="event-todo-list",
    ),
    path(
        "events/<uuid:event_id>/todos/<uuid:todo_id>/",
        EventTodoDetail.as_view(),
        name="event-todo-detail",
    ),
    path("todos/", ClassTodoListView.as_view(), name="class-todo-list"),
    path(
        "students/<uuid:student_id>/events/",
        StudentEventHistoryView.as_view(),
        name="student-event-history",
    ),
]
