import uuid
from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model

from .models import Entry


class MoneyField(forms.DecimalField):
    def to_python(self, value):
        if isinstance(value, str) and "," in value:
            value = value.replace(",", ".")
        return super().to_python(value)


class EntryForm(forms.Form):
    token = forms.UUIDField(initial=uuid.uuid4, widget=forms.HiddenInput)
    kind = forms.ChoiceField(label="Tipo", choices=Entry.Kind.choices)
    description = forms.CharField(label="Descrição", max_length=200)
    amount = MoneyField(label="Valor (R$)", max_digits=14, decimal_places=2, min_value=Decimal("0.01"),
                        widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0,00"}))
    date = forms.DateField(label="Data", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    recipient = forms.ModelChoiceField(label="Beneficiário do pró-labore", required=False,
                                       queryset=get_user_model().objects.none())

    def __init__(self, *args, organization, corporate, month, **kwargs):
        super().__init__(*args, **kwargs)
        self.month = month
        if corporate:
            self.fields["recipient"].queryset = get_user_model().objects.filter(
                is_active=True, memberships__organization=organization, memberships__is_active=True
            ).order_by("email")
        else:
            self.fields.pop("recipient")
            self.fields["kind"].choices = [
                pair for pair in Entry.Kind.choices if pair[0] != Entry.Kind.PROLABORE
            ]

    def clean_date(self):
        date = self.cleaned_data["date"]
        if date.replace(day=1) != self.month:
            raise forms.ValidationError("Escolha uma data no mês exibido.")
        return date

    def clean(self):
        data = super().clean()
        if data.get("kind") == Entry.Kind.PROLABORE and not data.get("recipient"):
            self.add_error("recipient", "Selecione um membro ativo.")
        return data
