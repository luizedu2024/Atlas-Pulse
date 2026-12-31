from decimal import Decimal
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from organizations.models import Organization, OrganizationMembership

from .models import Entry

pytestmark = pytest.mark.django_db


def create_member(name, org=None):
    user = get_user_model().objects.create_user(
        email=f"{name}@example.com", full_name=name, is_email_verified=True, password="test"
    )
    if org is None:
        org = Organization.objects.create(name=name, slug=name)
    return OrganizationMembership.objects.create(user=user, organization=org, role="admin")


@pytest.fixture
def member(client):
    membership = create_member("atlas")
    client.force_login(membership.user)
    client.get(ledger("personal"))
    return membership


def post(client, url, data=None):
    org = client.session.get("active_organization_id")
    return client.post(f"{url}&org={org}", data)


def ledger(scope="corporate", month="2026-01", void=None):
    url = reverse("finance") if void is None else reverse("finance_void", args=[void])
    return f"{url}?scope={scope}&month={month}"


def payload(kind="income", amount="100.50", **kwargs):
    return dict(kind=kind, amount=amount, date="2026-01-31", description="Test", token=str(uuid4()), **kwargs)


def totals(client, scope="corporate"):
    context = client.get(ledger(scope)).context
    return context["income"], context["expenses"], context["balance"]


def test_monthly_ledgers_and_prolabore(client, member):
    for row in [payload(), payload("expense", "10"), payload("prolabore", "30", recipient=member.user_id)]:
        assert post(client, ledger(), row).status_code == 302
    assert post(client, ledger("personal"), payload("expense", "5")).status_code == 302
    assert totals(client) == (Decimal("100.50"), 40, Decimal("60.50"))
    assert totals(client, "personal") == (30, 5, 25)
    assert client.get(ledger(month="2026-02")).context["balance"] == 0
    assert client.get(ledger()).context["previous_month"] == "2025-12"


def test_duplicate_and_void(client, member):
    data = payload("prolabore", "20", recipient=member.user_id)
    assert post(client, ledger(), data).status_code == 302
    post(client, ledger(), data)
    entry = Entry.objects.get()
    assert post(client, ledger("personal", void=entry.pk)).status_code in (403, 404)
    assert post(client, ledger(void=entry.pk)).status_code == 302
    entry.refresh_from_db()
    assert entry.voided_by == member.user and entry.voided_at
    assert totals(client) == totals(client, "personal") == (0, 0, 0)


def test_privacy_and_organization_isolation(client, member):
    assert post(client, ledger("personal"), payload()).status_code == 302
    private = Entry.objects.get()
    assert post(client, ledger(), payload()).status_code == 302
    colleague = create_member("colleague", member.organization)
    client.force_login(colleague.user)
    client.get(ledger("personal"))
    assert totals(client, "personal") == (0, 0, 0)
    assert post(client, ledger("personal", void=private.pk)).status_code == 404
    outsider = create_member("outsider")
    client.force_login(outsider.user)
    client.get(ledger("personal"))
    assert totals(client) == (0, 0, 0)
    assert post(client, ledger(void=Entry.objects.get(owner=None).pk)).status_code == 404
    post(client, ledger(), payload("prolabore", recipient=member.user_id))
    assert not Entry.objects.filter(organization=outsider.organization).exists()


def test_access(client, member):
    member.role = "viewer"
    member.save()
    assert client.get(ledger()).status_code == 403
    assert post(client, ledger(), payload()).status_code == 403
    client.logout()
    assert client.get(ledger("personal")).status_code == 302
    assert not Entry.objects.exists()


def test_invalid_amount_or_month(client, member):
    assert client.get(ledger(month="2026-13")).status_code == 400
    post(client, ledger(month="2026-02"), payload())
    for amount in ["0", "-1", "1.999"]:
        post(client, ledger(), payload(amount=amount))
    assert not Entry.objects.exists()


def test_token_conflict_and_recipient_visibility(client, member):
    recipient = create_member("recipient", member.organization)
    data = payload("prolabore", "250,50", recipient=recipient.user_id)
    assert post(client, ledger(), data).status_code == 302
    assert post(client, ledger(), dict(data, amount="251")).status_code == 409
    assert totals(client, "personal") == (0, 0, 0)
    client.force_login(recipient.user)
    assert totals(client, "personal") == (Decimal("250.50"), 0, Decimal("250.50"))
