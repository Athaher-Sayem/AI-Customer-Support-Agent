from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import DocumentViewSet, FAQViewSet

router = DefaultRouter()
router.register("documents", DocumentViewSet, basename="document")
router.register("faqs", FAQViewSet, basename="faq")

urlpatterns = [
    path("dashboard/", include(router.urls)),
]
