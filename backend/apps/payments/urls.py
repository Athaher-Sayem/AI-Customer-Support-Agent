from django.urls import path

from .views import InitiatePaymentView, payment_webhook_view

urlpatterns = [
    path("payments/initiate/", InitiatePaymentView.as_view(), name="payment-initiate"),
    path(
        "payments/webhooks/<str:gateway_name>/",
        payment_webhook_view,
        name="payment-webhook",
    ),
]
