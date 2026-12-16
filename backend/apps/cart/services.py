import secrets
from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction

from apps.catalog.models import ProductVariant

from .models import Cart, CartItem


class InsufficientStock(Exception):
    def __init__(self, available: int):
        self.available = available
        super().__init__(f"Only {available} left in stock")


class InvalidQuantity(Exception):
    pass


@dataclass(frozen=True)
class CartTotals:
    subtotal: Decimal
    item_count: int


def get_or_create_cart(user=None, session_key=None) -> Cart:
    if user is not None and user.is_authenticated:
        cart = Cart.objects.filter(user=user).first()
        if cart is None:
            cart = Cart.objects.create(user=user)
        return cart
    if session_key:
        cart = Cart.objects.filter(session_key=session_key, user__isnull=True).first()
        if cart is not None:
            return cart
    return Cart.objects.create(session_key=session_key or secrets.token_urlsafe(24))


def add_item(cart: Cart, variant_id: int, quantity: int) -> CartItem:
    if quantity < 1:
        raise InvalidQuantity("Quantity must be at least 1")
    variant = ProductVariant.objects.get(pk=variant_id)
    existing = CartItem.objects.filter(cart=cart, variant=variant).first()
    already = existing.quantity if existing else 0
    remaining = variant.stock - already
    if quantity > remaining:
        raise InsufficientStock(max(remaining, 0))
    if existing is not None:
        existing.quantity = already + quantity
        existing.save(update_fields=["quantity"])
        return existing
    return CartItem.objects.create(cart=cart, variant=variant, quantity=quantity)


def update_item(item: CartItem, quantity: int):
    if quantity < 0:
        raise InvalidQuantity("Quantity cannot be negative")
    if quantity == 0:
        item.delete()
        return None
    if quantity > item.variant.stock:
        raise InsufficientStock(item.variant.stock)
    item.quantity = quantity
    item.save(update_fields=["quantity"])
    return item


def merge_guest_cart(user, session_key: str) -> Cart:
    with transaction.atomic():
        user_cart = get_or_create_cart(user=user)
        guest_cart = Cart.objects.filter(session_key=session_key, user__isnull=True).first()
        if guest_cart is None:
            return user_cart
        for guest_item in guest_cart.items.select_related("variant"):
            variant = guest_item.variant
            existing = CartItem.objects.filter(cart=user_cart, variant=variant).first()
            if existing is None:
                qty = min(guest_item.quantity, variant.stock)
                if qty > 0:
                    CartItem.objects.create(cart=user_cart, variant=variant, quantity=qty)
            else:
                qty = min(existing.quantity + guest_item.quantity, variant.stock)
                if qty <= 0:
                    existing.delete()
                else:
                    existing.quantity = qty
                    existing.save(update_fields=["quantity"])
        guest_cart.delete()
        return user_cart


def cart_totals(cart: Cart) -> CartTotals:
    subtotal = Decimal("0.00")
    item_count = 0
    for item in cart.items.select_related("variant"):
        subtotal += item.variant.effective_price * item.quantity
        item_count += item.quantity
    return CartTotals(subtotal=subtotal, item_count=item_count)
