from django import forms

from .models import Event, Menu, WEEKDAYS


class MenuForm(forms.ModelForm):
    class Meta:
        model = Menu
        fields = ("name", "description", "calories")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class EventForm(forms.ModelForm):
    weekdays = forms.TypedMultipleChoiceField(
        label="Dias da semana", choices=WEEKDAYS, coerce=int,
        widget=forms.CheckboxSelectMultiple,
    )
    time = forms.TimeField(
        label="Horário", input_formats=["%H:%M"],
        widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
    )

    class Meta:
        model = Event
        fields = ("kind", "title", "time", "weekdays", "description", "menu")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, menus, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["menu"].queryset = menus
        self.fields["menu"].empty_label = "Sem cardápio"

    def clean_weekdays(self):
        return sorted(set(self.cleaned_data["weekdays"]))

    def clean(self):
        data = super().clean()
        if data.get("menu") and data.get("kind") != Event.Kind.MEAL:
            self.add_error("menu", "Escolha um cardápio apenas para refeições.")
        return data
