from rest_framework.routers import DefaultRouter

from .views import ConnectionViewSet

router = DefaultRouter()
router.register("dashboard/connections", ConnectionViewSet, basename="dashboard-connection")

urlpatterns = router.urls
