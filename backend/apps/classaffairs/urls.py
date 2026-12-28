from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import (
    ClassRoleViewSet,
    CourseEntryViewSet,
    DormBedViewSet,
    DormRoomViewSet,
    DutyAssignmentViewSet,
    ItemPurchaseViewSet,
    SeatViewSet,
    SeatingPlanViewSet,
)
from .export_views import ClassAffairsExportView


router = SimpleRouter()
router.register("seating-plans", SeatingPlanViewSet, basename="seating-plan")
router.register("roles", ClassRoleViewSet, basename="class-role")
router.register("items", ItemPurchaseViewSet, basename="item-purchase")
router.register("duties", DutyAssignmentViewSet, basename="duty-assignment")
router.register("dorm-rooms", DormRoomViewSet, basename="dorm-room")
router.register("dorm-beds", DormBedViewSet, basename="dorm-bed")
router.register("courses", CourseEntryViewSet, basename="course-entry")

seats = SeatViewSet.as_view({"get": "list", "post": "create"})
seat_detail = SeatViewSet.as_view(
    {"get": "retrieve", "patch": "partial_update", "delete": "destroy"}
)

urlpatterns = router.urls + [
    path(
        "seating-plans/<uuid:plan_id>/seats/<uuid:pk>/swap/",
        SeatViewSet.as_view({"post": "swap"}),
    ),
    path(
        "exports/<str:sheet_name>/",
        ClassAffairsExportView.as_view(),
        name="class-affairs-export",
    ),
    path(
        "seating-plans/<uuid:plan_id>/seats/",
        seats,
        name="seat-list",
    ),
    path(
        "seating-plans/<uuid:plan_id>/seats/<uuid:pk>/",
        seat_detail,
        name="seat-detail",
    ),
]
