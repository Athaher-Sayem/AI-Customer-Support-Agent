from django.db import transaction
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.response import Response

from .models import Business, BusinessMember, WidgetKey
from .serializers import BusinessCreateSerializer, BusinessSerializer


class BusinessViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = BusinessSerializer

    def get_queryset(self):
        return Business.objects.filter(members__user=self.request.user).distinct().order_by("id")

    def get_serializer_class(self):
        if self.action == "create":
            return BusinessCreateSerializer
        return BusinessSerializer

    def create(self, request, *args, **kwargs):
        input_serializer = BusinessCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            business = input_serializer.save()
            BusinessMember.objects.create(business=business, user=request.user, role="owner")
            WidgetKey.objects.create(business=business)
        output = BusinessSerializer(business, context={"request": request, "role": "owner"})
        return Response(output.data, status=status.HTTP_201_CREATED)
