import httpx
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.orders.models import Order

from .gateways.base import UnknownGateway
from .gateways.bkash import BkashSandboxError
from .gateways.registry import get_gateway
from .gateways.sslcommerz import SslcommerzSandboxError
from .models import Payment
from .serializers import InitiatePaymentSerializer


class InitiatePaymentView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = InitiatePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = get_object_or_404(
            Order,
            order_number=serializer.validated_data["order_number"],
            user=request.user,
        )
        if order.payment_status == "paid":
            return Response({"detail": "Order is already paid"}, status=status.HTTP_400_BAD_REQUEST)
        gateway_name = serializer.validated_data["gateway"]
        try:
            gateway = get_gateway(gateway_name)
        except UnknownGateway:
            return Response(
                {"detail": "Unknown payment gateway"}, status=status.HTTP_400_BAD_REQUEST
            )
        callback_url = request.build_absolute_uri(f"/api/v1/payments/webhooks/{gateway_name}/")
        try:
            initiation = gateway.initiate(order, callback_url=callback_url)
        except (httpx.HTTPError, BkashSandboxError, SslcommerzSandboxError):
            return Response(
                {"detail": "Payment provider unavailable"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        payment = Payment.objects.create(
            order=order,
            gateway=gateway_name,
            amount=order.total,
            status="initiated",
            transaction_id=initiation.payment_id,
            raw_response=initiation.raw,
        )
        return Response(
            {
                "payment_id": payment.id,
                "gateway": gateway_name,
                "redirect_url": initiation.redirect_url,
                "status": payment.status,
            },
            status=status.HTTP_201_CREATED,
        )


@csrf_exempt
@require_POST
def payment_webhook_view(request, gateway_name):
    try:
        gateway = get_gateway(gateway_name)
    except UnknownGateway:
        return JsonResponse({"detail": "Unknown payment gateway"}, status=404)

    body = request.body
    if not gateway.verify_webhook_signature(request.headers, body):
        return JsonResponse({"detail": "Invalid signature"}, status=400)
    try:
        result = gateway.parse_webhook(request.headers, body)
    except (ValueError, NotImplementedError):
        return JsonResponse({"detail": "Invalid payload"}, status=400)

    with transaction.atomic():
        order = Order.objects.select_for_update().filter(order_number=result.order_number).first()
        if order is None:
            return JsonResponse({"detail": "Order not found"}, status=404)
        if result.amount != order.total:
            return JsonResponse({"detail": "Amount mismatch"}, status=400)
        payment = (
            Payment.objects.select_for_update()
            .filter(order=order, gateway=gateway_name)
            .order_by("-id")
            .first()
        )
        if payment is None:
            payment = Payment.objects.create(
                order=order, gateway=gateway_name, amount=order.total, status="initiated"
            )
        if payment.status == "success":
            return JsonResponse({"status": "already_processed"})
        payment.status = "success" if result.success else "failed"
        payment.transaction_id = result.transaction_id
        payment.raw_response = result.raw
        payment.save()
        if result.success:
            order.payment_status = "paid"
            order.save(update_fields=["payment_status", "updated_at"])
        elif order.payment_status == "unpaid":
            order.payment_status = "failed"
            order.save(update_fields=["payment_status", "updated_at"])
    return JsonResponse({"status": payment.status})
