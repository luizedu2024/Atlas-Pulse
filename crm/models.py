from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Contact(models.Model):
    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE)
    name = models.CharField("Nome", max_length=150)
    company = models.CharField("Empresa", max_length=180, blank=True)
    email = models.EmailField("E-mail", blank=True)
    phone = models.CharField("Telefone", max_length=40, blank=True)

    class Meta:
        ordering = ["name", "pk"]

    def __str__(self):
        return f"{self.name} ({self.company})" if self.company else self.name


class Deal(models.Model):
    class Stage(models.TextChoices):
        LEAD = "lead", "Prospecção"
        QUALIFIED = "qualified", "Qualificação"
        PROPOSAL = "proposal", "Proposta"
        WON = "won", "Ganho"
        LOST = "lost", "Perdido"

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE)
    contact = models.ForeignKey(Contact, on_delete=models.RESTRICT, related_name="deals", verbose_name="Contato")
    title = models.CharField("Oportunidade", max_length=180)
    stage = models.CharField("Etapa", max_length=16, choices=Stage.choices, default=Stage.LEAD)
    value = models.DecimalField("Valor (R$)", max_digits=14, decimal_places=2, default=0,
                                validators=[MinValueValidator(0)])
    next_follow_up = models.DateField("Próximo contato", blank=True, null=True)

    class Meta:
        ordering = [models.F("next_follow_up").asc(nulls_last=True), "-pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(value__gte=0), name="crm_nonnegative_value"),
        ]

    def clean(self):
        if self.contact_id and self.contact.organization_id != self.organization_id:
            raise ValidationError({"contact": "Selecione um contato da organização ativa."})


class DealNote(models.Model):
    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
