import uuid

from django.conf import settings
from django.db import models


class Entry(models.Model):
    class Kind(models.TextChoices):
        INCOME = "income", "Receita"
        EXPENSE = "expense", "Despesa"
        PROLABORE = "prolabore", "Pró-labore"

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE)
    # Null for corporate-only entries. For pró-labore, owner is the recipient.
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    date = models.DateField()
    description = models.CharField(max_length=200)
    token = models.UUIDField(default=uuid.uuid4)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="+", on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="+", null=True, on_delete=models.PROTECT)
    voided_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["-date", "-pk"]
        indexes = [models.Index(fields=["organization", "date"])]
        constraints = [
            models.UniqueConstraint(fields=["organization", "created_by", "token"], name="finance_idempotency"),
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="finance_positive_amount"),
            models.CheckConstraint(
                condition=models.Q(kind__in=["income", "expense"]) |
                models.Q(kind="prolabore", owner__isnull=False),
                name="finance_valid_kind_and_recipient",
            ),
        ]
