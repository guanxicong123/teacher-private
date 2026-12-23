from rest_framework.routers import SimpleRouter

from .views import ClassroomViewSet

router = SimpleRouter()
router.register("classes", ClassroomViewSet, basename="classroom")
urlpatterns = router.urls
