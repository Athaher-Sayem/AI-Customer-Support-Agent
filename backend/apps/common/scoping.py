from django.db import models


class BusinessScopedQuerySet(models.QuerySet):
    def for_business(self, business):
        return self.filter(business=business)


class BusinessScopedManager(models.Manager.from_queryset(BusinessScopedQuerySet)):
    pass


class BusinessScopedModel(models.Model):
    business = models.ForeignKey(
        "tenants.Business", on_delete=models.CASCADE, related_name="%(class)s_set"
    )

    objects = BusinessScopedManager()

    class Meta:
        abstract = True
