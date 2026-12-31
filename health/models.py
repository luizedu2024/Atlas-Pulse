from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


WEEKDAYS = tuple(enumerate((
    "Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira",
    "Sexta-feira", "Sábado", "Domingo",
)))


def validate_weekdays(days):
    if not isinstance(days, list) or not days or any(
        type(day) is not int or day not in range(7) for day in days
    ):
        raise ValidationError("Escolha pelo menos um dia da semana válido.")


class PersonalRecord(models.Model):
    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        abstract = True


class Menu(PersonalRecord):
    name = models.CharField("Nome do cardápio", max_length=120)
    description = models.TextField("Alimentos e porções", max_length=2000, blank=True)
    calories = models.PositiveIntegerField("Calorias estimadas por refeição (kcal)")

    class Meta:
        ordering = ["name", "pk"]
        indexes = [models.Index(fields=["organization", "owner"])]

    def __str__(self):
        return f"{self.name} ({self.calories} kcal)"


class Event(PersonalRecord):
    class Kind(models.TextChoices):
        WORKOUT = "workout", "Treino"
        MEDICATION = "medication", "Medicamento"
        MEAL = "meal", "Refeição"

    kind = models.CharField("Tipo", max_length=12, choices=Kind.choices)
    title = models.CharField("Nome", max_length=120)
    description = models.TextField("Descrição", max_length=2000, blank=True)
    time = models.TimeField("Horário")
    weekdays = models.JSONField(validators=[validate_weekdays])
    menu = models.ForeignKey(Menu, verbose_name="Cardápio", on_delete=models.RESTRICT, null=True, blank=True)
    last_confirmed_date = models.DateField(null=True, editable=False)

    class Meta:
        ordering = ["time", "pk"]
        indexes = [models.Index(fields=["organization", "owner", "kind"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(menu__isnull=True) | models.Q(kind="meal"),
                name="health_menu_only_for_meal",
            ),
        ]

    def clean(self):
        if self.menu_id and not Menu.objects.filter(
            pk=self.menu_id, organization_id=self.organization_id, owner_id=self.owner_id,
        ).exists():
            raise ValidationError({"menu": "Cardápio indisponível."})
