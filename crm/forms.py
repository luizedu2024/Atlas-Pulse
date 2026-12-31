from django import forms

from .models import Contact, Deal


class ContactForm(forms.ModelForm):
    class Meta:
        model = Contact
        fields = ["name", "company", "email", "phone"]


class DealForm(forms.ModelForm):
    note = forms.CharField(label="Registrar interação", required=False, widget=forms.Textarea(attrs={"rows": 3}))

    class Meta:
        model = Deal
        fields = ["title", "contact", "stage", "value", "next_follow_up"]
        widgets = {
            "next_follow_up": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "value": forms.NumberInput(attrs={"min": 0}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["contact"].queryset = Contact.objects.filter(organization_id=self.instance.organization_id)
