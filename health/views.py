from functools import wraps
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q, RestrictedError
from django.http import HttpResponseBadRequest, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from django.views.decorators.debug import sensitive_post_parameters

from .forms import EventForm, MenuForm
from .models import Event, Menu, WEEKDAYS


def personal_view(view):
    @never_cache
    @login_required
    @sensitive_post_parameters()
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        # ActiveOrganizationMiddleware selects an active membership for this user.
        org = request.organization
        if not org:
            return redirect("onboarding")
        if not org.is_active or (
            (request.method == "POST" or "org" in request.GET)
            and request.GET.get("org") != str(org.pk)
        ):
            raise PermissionDenied
        try:
            zone = ZoneInfo(org.timezone)
        except (ZoneInfoNotFoundError, ValueError):
            zone = timezone.get_default_timezone()
        now = timezone.localtime(timezone.now(), zone)
        scope = {"organization": org, "owner": request.user}
        return view(request, scope, now, *args, **kwargs)
    return wrapper


def selected_day(request, now):
    value = request.GET.get("day", str(now.weekday()))
    if value in {str(day) for day, _ in WEEKDAYS}:
        return int(value)
    return None


def agenda(day):
    return redirect(f"{reverse('health')}?day={day}")


@personal_view
@require_http_methods(["GET", "POST"])
def index(request, scope, now, model=None, pk=None):
    if request.method == "POST" and model is None:
        return HttpResponseNotAllowed(["GET"])
    day = selected_day(request, now)
    if day is None:
        return HttpResponseBadRequest("Dia inválido.")

    menus = Menu.objects.filter(**scope)
    events = Event.objects.filter(**scope).filter(Q(menu=None) | Q(menu__in=menus))
    editing_event = get_object_or_404(events, pk=pk) if pk is not None and model is Event else None
    editing_menu = get_object_or_404(menus, pk=pk) if pk is not None and model is Menu else None
    data = request.POST if request.method == "POST" else None
    event_form = EventForm(
        data if model is Event else None,
        instance=editing_event or Event(**scope, weekdays=[day]), menus=menus,
    )
    menu_form = MenuForm(
        data if model is Menu else None,
        instance=editing_menu or Menu(**scope), auto_id="id_menu_%s",
    )
    if event_form.is_valid():
        event = event_form.save(commit=False)
        fields = set(event_form.changed_data)
        if fields.intersection({"kind", "time", "title"}):
            event.last_confirmed_date = None
            fields.add("last_confirmed_date")
        event.save(update_fields=fields if editing_event else None)
        return agenda(day if day in event.weekdays else event.weekdays[0])
    if menu_form.is_valid():
        menu_form.save()
        return agenda(day)

    daily = [event for event in events.select_related("menu") if day in event.weekdays]
    return render(request, "health/index.html", {
        "days": [{"value": value, "label": label} for value, label in WEEKDAYS],
        "day": day, "today": now.weekday(), "today_date": now.date(),
        "timezone_name": str(now.tzinfo),
        "events": daily, "menus": menus,
        "calories": sum(event.menu.calories for event in daily if event.menu_id),
        "event_form": event_form, "menu_form": menu_form,
        "editing_event": editing_event, "editing_menu": editing_menu,
    })


@personal_view
@require_POST
def delete(request, scope, now, model, pk):
    day = selected_day(request, now)
    if day is None:
        return HttpResponseBadRequest("Dia inválido.")
    record = get_object_or_404(model, pk=pk, **scope)
    try:
        record.delete()
    except RestrictedError:
        messages.error(request, "Desvincule o cardápio das refeições antes de excluí-lo.")
    return agenda(day)


@personal_view
@require_GET
def reminders(request, scope, now):
    if "org" not in request.GET or request.GET.get("owner", str(request.user.pk)) != str(request.user.pk):
        raise PermissionDenied
    medications = Event.objects.filter(
        **scope, kind=Event.Kind.MEDICATION, time__lte=now.time(),
    ).exclude(last_confirmed_date=now.date())
    due = []
    for event in medications:
        if now.weekday() in event.weekdays:
            path = reverse("health_reminder_confirm", args=[event.pk])
            due.append({
                "id": event.pk, "name": event.title, "time": event.time.strftime("%H:%M"),
                "confirm_url": f"{path}?org={request.organization.pk}",
            })
    return JsonResponse({"date": now.date().isoformat(), "due": due})


@personal_view
@require_POST
def confirm(request, scope, now, pk):
    medication = get_object_or_404(Event, pk=pk, kind=Event.Kind.MEDICATION, **scope)
    if (
        request.POST.get("date") != now.date().isoformat()
        or now.weekday() not in medication.weekdays
        or medication.time > now.time()
    ):
        return HttpResponseBadRequest("Lembrete fora do horário ou dia indicado.")
    # Do not apply a confirmation to a schedule edited during this request.
    updated = Event.objects.filter(
        **scope, pk=pk, kind=Event.Kind.MEDICATION, title=medication.title,
        time=medication.time, weekdays=medication.weekdays,
    ).update(last_confirmed_date=now.date())
    if not updated:
        return JsonResponse({"confirmed": False}, status=409)
    return JsonResponse({"confirmed": True})
