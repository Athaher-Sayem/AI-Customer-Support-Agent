from django.shortcuts import get_object_or_404
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Address
from apps.cart.services import InsufficientStock

from .coupons import CouponError, compute_discount, validate_coupon
from .models import Order
from .serializers import (
    CheckoutSerializer,
    CouponValidateSerializer,
    OrderSerializer,
)
from .services import (
    EmptyCart,
    InvalidTransition,
    create_order_from_cart,
    transition_order_status,
)


class OrderViewSet(viewsets.GenericViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "order_number"

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .select_related("coupon")
            .prefetch_related("items", "status_history")
        )

    def create(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        address = get_object_or_404(Address, pk=data["address_id"], user=request.user)
        try:
            order = create_order_from_cart(
                request.user,
                address,
                coupon_code=data.get("coupon_code") or None,
                payment_method=data["payment_method"],
            )
        except (InsufficientStock, CouponError, EmptyCart) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, order_number=None):
        order = self.get_object()
        try:
            order = transition_order_status(
                order, "cancelled", changed_by=request.user, note="Cancelled by customer"
            )
        except InvalidTransition as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrderSerializer(order).data)


class CouponValidateView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = CouponValidateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        code = serializer.validated_data["code"]
        subtotal = serializer.validated_data["subtotal"]
        try:
            coupon = validate_coupon(code, subtotal)
        except CouponError as exc:
            return Response(
                {"detail": str(exc), "valid": False}, status=status.HTTP_400_BAD_REQUEST
            )
        return Response(
            {
                "valid": True,
                "code": coupon.code,
                "discount": str(compute_discount(coupon, subtotal)),
            }
        )
