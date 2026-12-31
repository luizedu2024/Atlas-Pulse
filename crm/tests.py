from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from organizations.models import Organization, OrganizationMembership

from .models import Contact, Deal, DealNote

pytestmark = pytest.mark.django_db


@pytest.fixture
def member(client):
    user = get_user_model().objects.create_user(
        email="seller@example.com", full_name="Seller", is_email_verified=True, password="test"
    )
    org = Organization.objects.create(name="Atlas", slug="atlas")
    membership = OrganizationMembership.objects.create(user=user, organization=org, role="admin")
    client.force_login(user)
    return membership


def test_login_required(client):
    response = client.get(reverse("crm"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


def test_deal_lifecycle(client, member):
    response = client.post(reverse("contact_create"), {
        "name": "Ana", "company": "Sol", "email": "ana@example.com", "phone": "11999999999",
    })
    assert response.status_code == 302
    contact = Contact.objects.get(organization=member.organization, name="Ana")
    data = {
        "contact": contact.pk, "title": "Contrato anual", "value": "1200.50", "stage": "proposal",
        "next_follow_up": (timezone.localdate() - timedelta(days=1)).isoformat(),
    }
    assert client.post(reverse("deal_create"), data).status_code == 302
    deal = Deal.objects.get(organization=member.organization, contact=contact)
    summary = client.get(reverse("crm")).context
    assert summary["open_total"] == Decimal("1200.50")
    assert summary["due_count"] == 1

    url = reverse("deal_edit", args=[deal.pk])
    response = client.post(url, {**data, "stage": "won", "note": "Contrato assinado"})
    assert response.status_code == 302
    note = DealNote.objects.get(deal=deal)
    assert note.author == member.user
    assert note.body == "Contrato assinado"
    summary = client.get(reverse("crm")).context
    assert summary["open_total"] == summary["due_count"] == 0
    assert summary["won_total"] == Decimal("1200.50")


def test_other_organization_hidden_and_rejected(client, member):
    other = Organization.objects.create(name="Other", slug="other")
    contact = Contact.objects.create(organization=other, name="Hidden contact")
    deal = Deal.objects.create(organization=other, contact=contact, title="Hidden contract", value=300, stage="lead")
    response = client.get(reverse("crm"), {"q": "Hidden"})
    assert b"Hidden contact" not in response.content
    assert b"Hidden contract" not in response.content
    assert response.context["open_total"] == 0
    assert client.get(reverse("contact_edit", args=[contact.pk])).status_code == 404
    assert client.post(reverse("deal_edit", args=[deal.pk]), {}).status_code == 404
    response = client.post(reverse("deal_create"), {
        "contact": contact.pk, "title": "Invalid", "value": "1", "stage": "lead",
    })
    assert "contact" in response.context["form"].errors
    assert Deal.objects.count() == 1


def test_invalid_deal(client, member):
    contact = Contact.objects.create(organization=member.organization, name="Ana")
    response = client.post(reverse("deal_create"), {
        "contact": contact.pk, "title": "Invalid", "value": "-1", "stage": "unknown",
    })
    assert {"value", "stage"} <= set(response.context["form"].errors)
    assert not Deal.objects.exists()


def test_viewer_can_read_but_cannot_write(client, member):
    member.role = "viewer"
    member.save()
    assert client.get(reverse("crm")).status_code == 200
    assert client.post(reverse("contact_create"), {"name": "Ana"}).status_code == 403
    assert client.post(reverse("deal_create"), {}).status_code == 403
    assert not Contact.objects.exists()


def test_invalid_edit_and_stale_form_do_not_create_contact(client, member):
    data = {"name": "Ana"}
    assert client.post(reverse("contact_edit", args=[0]), data).status_code == 404
    assert client.post(reverse("contact_create") + "?org=other", data).status_code == 403
    assert not Contact.objects.exists()
