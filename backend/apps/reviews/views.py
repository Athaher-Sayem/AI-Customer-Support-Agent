from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from apps.orders.models import OrderItem

from .models import Review
from .serializers import ReviewCreateSerializer, ReviewSerializer


class ProductReviewsView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get(self, request, slug):
        product = get_object_or_404(Product, slug=slug, is_active=True)
        reviews = product.reviews.select_related("user").order_by("-created_at", "-id")
        return Response(ReviewSerializer(reviews, many=True).data)

    def post(self, request, slug):
        product = get_object_or_404(Product, slug=slug, is_active=True)
        serializer = ReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        order_item = get_object_or_404(
            OrderItem.objects.select_related("order", "variant"), pk=data["order_item_id"]
        )
        if order_item.order.user_id != request.user.id:
            return Response(
                {"detail": "You can only review your own purchases."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if order_item.variant.product_id != product.id:
            return Response(
                {"detail": "This purchase is for a different product."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if order_item.order.status != "delivered":
            return Response(
                {"detail": "Only delivered purchases can be reviewed."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if Review.objects.filter(order_item=order_item).exists():
            return Response(
                {"detail": "You have already reviewed this purchase."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        review = Review.objects.create(
            product=product,
            user=request.user,
            order_item=order_item,
            rating=data["rating"],
            text=data.get("text", ""),
        )
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)
