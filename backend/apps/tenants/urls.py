from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    BusinessSettingsView,
    BusinessViewSet,
    LeadCreateView,
    LogoUploadView,
    WidgetKeyViewSet,
    WidgetSettingsView,
)

router = DefaultRouter()
router.register("businesses", BusinessViewSet, basename="business")
router.register("dashboard/settings/widget-keys", WidgetKeyViewSet, basename="widget-key")

urlpatterns = [
    path("public/leads/", LeadCreateView.as_view(), name="public-leads"),
    path(
        "dashboard/settings/widget/",
        WidgetSettingsView.as_view(),
        name="dashboard-settings-widget",
    ),
    path(
        "dashboard/settings/logo/",
        LogoUploadView.as_view(),
        name="dashboard-settings-logo",
    ),
    path(
        "dashboard/settings/business/",
        BusinessSettingsView.as_view(),
        name="dashboard-settings-business",
    ),
    path("", include(router.urls)),
]
