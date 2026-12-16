from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product, ProductVariant

from .models import WishlistItem
from .serializers import (
    AddCartItemSerializer,
    CartItemSerializer,
    CartSerializer,
    MergeCartSerializer,
    UpdateCartItemSerializer,
    WishlistItemSerializer,
)
from .services import (
    InsufficientStock,
    InvalidQuantity,
    add_item,
    get_or_create_cart,
    merge_guest_cart,
    update_item,
)


def _cart_for_request(request):
    if request.user.is_authenticated:
        return get_or_create_cart(user=request.user)
    session_key = request.headers.get("X-Cart-Session")
    return get_or_create_cart(session_key=session_key)


class CartView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        cart = _cart_for_request(request)
        return Response(CartSerializer(cart).data)


class CartItemsView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = AddCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = _cart_for_request(request)
        variant = get_object_or_404(ProductVariant, pk=serializer.validated_data["variant_id"])
        try:
            item = add_item(cart, variant.id, serializer.validated_data["quantity"])
        except InsufficientStock as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except InvalidQuantity as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CartItemSerializer(item).data, status=status.HTTP_201_CREATED)


class CartItemDetailView(APIView):
    permission_classes = [permissions.AllowAny]

    def _get_item(self, request, pk):
        cart = _cart_for_request(request)
        return get_object_or_404(cart.items.select_related("variant", "variant__product"), pk=pk)

    def patch(self, request, pk):
        serializer = UpdateCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = self._get_item(request, pk)
        try:
            updated = update_item(item, serializer.validated_data["quantity"])
        except InsufficientStock as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        if updated is None:
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response(CartItemSerializer(updated).data)

    def delete(self, request, pk):
        item = self._get_item(request, pk)
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CartMergeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = MergeCartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = merge_guest_cart(request.user, serializer.validated_data["session_key"])
        return Response(CartSerializer(cart).data)


class WishlistView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        items = WishlistItem.objects.filter(user=request.user).select_related("product")
        return Response(WishlistItemSerializer(items, many=True).data)

    def post(self, request):
        product_id = request.data.get("product_id")
        product = get_object_or_404(Product, pk=product_id, is_active=True)
        item, created = WishlistItem.objects.get_or_create(user=request.user, product=product)
        return Response(
            WishlistItemSerializer(item).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class WishlistDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, product_id):
        WishlistItem.objects.filter(user=request.user, product_id=product_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
