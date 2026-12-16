from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CouponValidateView, OrderViewSet

router = DefaultRouter()
router.register("orders", OrderViewSet, basename="order")

urlpatterns = [
    path("coupons/validate/", CouponValidateView.as_view(), name="coupon-validate"),
    path("", include(router.urls)),
]
