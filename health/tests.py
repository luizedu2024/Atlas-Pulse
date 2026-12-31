from datetime import datetime, timezone

import pytest
from django.urls import reverse

from organizations.models import Organization, OrganizationMembership

from .models import Event, Menu

pytestmark = pytest.mark.django_db


@pytest.fixture
def member(client, django_user_model):
    user = django_user_model.objects.create_user(
        email="member@example.com", full_name="Member", is_email_verified=True,
    )
    org = Organization.objects.create(name="Atlas", slug="atlas")
    client.force_login(user)
    return OrganizationMembership.objects.create(user=user, organization=org)


def url(action, org, pk=None):
    path = reverse(f"health_{action}", args=[pk] if pk is not None else [])
    return f"{path}?org={org.pk}&day=0"


def event_data(**changes):
    return {
        "kind": "workout", "title": "Academia", "time": "07:30",
        "description": "Treino A", "weekdays": [0, 2], **changes,
    }


def test_access_requires_login_and_active_membership(client, member):
    member.is_active = False
    member.save()
    assert client.get(reverse("health")).status_code in (302, 403)
    create = url("event_create", member.organization)
    assert client.post(create, event_data()).status_code in (302, 403)
    client.logout()
    assert client.get(reverse("health")).url.startswith(reverse("login"))
    assert client.post(create, event_data()).url.startswith(reverse("login"))
    assert not Event.objects.exists()


def test_workout_and_medication_schedule(client, member):
    org = member.organization
    assert client.post(url("event_create", org), event_data()).status_code == 302
    workout = Event.objects.get(organization=org, owner=member.user)
    assert workout.weekdays == [0, 2]
    assert workout.description == "Treino A"
    medication = event_data(kind="medication", title="Medicamento A", time="18:15", weekdays=[1])
    assert client.post(url("event_create", org), medication).status_code == 302
    monday = client.get(reverse("health"), {"day": 0})
    assert list(monday.context["events"]) == [workout]
    tuesday = client.get(reverse("health"), {"day": 1})
    drug = Event.objects.get(kind="medication")
    assert list(tuesday.context["events"]) == [drug]

    edit = url("event_edit", org, workout.pk)
    assert client.get(edit).status_code == 200
    assert client.post(edit, event_data(time="08:45", weekdays=[3])).status_code == 302
    workout.refresh_from_db()
    assert workout.time.strftime("%H:%M") == "08:45"
    assert not client.get(reverse("health"), {"day": 0}).context["events"]
    delete = url("event_delete", org, workout.pk)
    assert client.get(delete).status_code == 405
    assert client.post(delete).status_code == 302
    assert list(Event.objects.all()) == [drug]


def test_reminders_follow_local_day_and_confirmation(client, member, monkeypatch):
    org = member.organization
    org.timezone = "America/Sao_Paulo"
    org.save()
    # Tuesday in UTC, still Monday at 22:00 in São Paulo.
    monkeypatch.setattr("django.utils.timezone.now", lambda: datetime(2026, 1, 6, 1, tzinfo=timezone.utc))
    for title, time, day in [("Due", "22:00", 0), ("Later", "22:30", 0), ("Tomorrow", "07:00", 1)]:
        medication = event_data(kind="medication", title=title, time=time, weekdays=[day])
        assert client.post(url("event_create", org), medication).status_code == 302
    endpoint = url("reminders", org)
    assert client.get(f"{endpoint}&owner=0").status_code == 403
    response = client.get(endpoint)
    assert "no-store" in response["Cache-Control"]
    assert response.json()["date"] == "2026-01-05"
    reminder, = response.json()["due"]
    assert reminder["name"] == "Due" and reminder["time"] == "22:00"
    confirm = reminder["confirm_url"]
    assert client.get(confirm).status_code == 405
    assert client.post(confirm, {"date": "2026-01-04"}).status_code == 400
    date = {"date": "2026-01-05"}
    assert client.post(confirm, date).json()["confirmed"]
    assert client.post(confirm, date).json()["confirmed"]
    assert client.get(endpoint).json()["due"] == []
    later = Event.objects.get(title="Later")
    assert client.post(url("reminder_confirm", org, later.pk), date).status_code == 400
    rescheduled = event_data(kind="medication", title="Due", time="22:15", weekdays=[0])
    assert client.post(url("event_edit", org, reminder["id"]), rescheduled).status_code == 302
    assert Event.objects.get(pk=reminder["id"]).last_confirmed_date is None
    monkeypatch.setattr("django.utils.timezone.now", lambda: datetime(2026, 1, 6, 1, 15, tzinfo=timezone.utc))
    due, = client.get(endpoint).json()["due"]
    assert due["id"] == reminder["id"] and due["time"] == "22:15"


def test_meal_calories_follow_menu_edits_and_weekdays(client, member):
    org = member.organization
    data = {"name": "Arroz e feijão", "description": "Uma porção", "calories": 325}
    assert client.post(url("menu_create", org), data).status_code == 302
    menu = Menu.objects.get(owner=member.user, organization=org)
    invalid = client.post(url("event_create", org), event_data(menu=menu.pk))
    assert "menu" in invalid.context["event_form"].errors
    assert not Event.objects.exists()
    for title, time, days in [("Almoço", "12:00", [0, 1]), ("Jantar", "19:00", [0])]:
        meal = event_data(kind="meal", title=title, time=time, weekdays=days, menu=menu.pk)
        assert client.post(url("event_create", org), meal).status_code == 302

    def calories(day):
        return client.get(reverse("health"), {"day": day}).context["calories"]

    assert [calories(day) for day in range(3)] == [650, 325, 0]
    edit = url("menu_edit", org, menu.pk)
    assert client.get(edit).status_code == 200
    assert client.post(edit, {**data, "calories": 400}).status_code == 302
    assert calories(0) == 800
    delete = url("menu_delete", org, menu.pk)
    assert client.get(delete).status_code == 405
    assert client.post(delete).status_code == 302
    assert calories(0) == 800
    for meal in Event.objects.all():
        assert client.post(url("event_delete", org, meal.pk)).status_code == 302
    assert client.post(delete).status_code == 302
    assert not Menu.objects.exists()


@pytest.mark.parametrize("other_owner", [True, False], ids=["colleague", "another-organization"])
def test_private_records_are_inaccessible(client, member, django_user_model, other_owner):
    org = member.organization
    if other_owner:
        user = django_user_model.objects.create_user(email="other@example.com")
        foreign_org = org
    else:
        user = member.user
        foreign_org = Organization.objects.create(name="Zeta", slug="zeta")
    OrganizationMembership.objects.create(user=user, organization=foreign_org)
    private = {"owner": user, "organization": foreign_org}
    menu = Menu.objects.create(**private, name="Private food", calories=450)
    event = Event.objects.create(**private, **event_data(
        kind="medication", title="Secret drug", weekdays=list(range(7)), time="00:00",
    ))
    page = client.get(reverse("health"), {"day": 0})
    assert not page.context["events"] and not page.context["menus"]
    assert client.get(url("reminders", org)).json()["due"] == []
    assert client.post(url("reminder_confirm", org, event.pk), {"date": "2026-01-05"}).status_code == 404
    assert b"Private food" not in page.content and b"Secret drug" not in page.content
    for kind, record in [("menu", menu), ("event", event)]:
        edit = url(f"{kind}_edit", org, record.pk)
        assert client.get(edit).status_code == 404
        assert client.post(edit, {}).status_code == 404
        assert client.post(url(f"{kind}_delete", org, record.pk)).status_code == 404
    response = client.post(url("event_create", org), event_data(kind="meal", menu=menu.pk))
    assert "menu" in response.context["event_form"].errors
    assert Event.objects.count() == 1


def test_invalid_inputs_and_stale_organization(client, member):
    org = member.organization
    assert client.post(url("event_edit", org, 0), event_data()).status_code == 404
    assert client.post(url("menu_edit", org, 0), {"name": "Menu", "calories": 120}).status_code == 404
    assert client.get(reverse("health_reminders")).status_code == 403
    assert client.post(reverse("health_event_create") + "?org=invalid", event_data()).status_code == 403
    assert client.get(reverse("health"), {"day": 7}).status_code == 400
    for field, value in [("weekdays", []), ("weekdays", [7]), ("time", "25:00"), ("kind", "other")]:
        response = client.post(url("event_create", org), event_data(**{field: value}))
        assert field in response.context["event_form"].errors
    for calories in ["", "-1", "5.2"]:
        response = client.post(url("menu_create", org), {"name": "Menu", "calories": calories})
        assert "calories" in response.context["menu_form"].errors
    assert not Menu.objects.exists() and not Event.objects.exists()
