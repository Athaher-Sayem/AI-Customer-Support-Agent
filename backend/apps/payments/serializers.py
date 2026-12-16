from rest_framework import serializers

from .models import Payment


class InitiatePaymentSerializer(serializers.Serializer):
    order_number = serializers.CharField()
    gateway = serializers.ChoiceField(choices=["cod", "bkash", "sslcommerz"])


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ["id", "order", "gateway", "amount", "status", "transaction_id", "created_at"]
