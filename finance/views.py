from datetime import date, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import Http404, HttpResponse, HttpResponseBadRequest, HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from organizations.models import OrganizationMembership

from .forms import EntryForm
from .models import Entry


@login_required
@require_http_methods(["GET", "POST"])
def ledger(request, pk=None):
    org = request.organization
    if not org:
        return redirect("onboarding")
    if not org.is_active or (request.method == "POST" and request.GET.get("org") != str(org.pk)):
        raise PermissionDenied
    is_admin = request.user.memberships.filter(
        organization=org, is_active=True, role=OrganizationMembership.Role.ADMIN
    ).exists()
    scope = request.GET.get("scope", "corporate" if is_admin else "personal")
    if scope not in ("corporate", "personal"):
        return HttpResponseBadRequest()
    corporate = scope == "corporate"
    if corporate and not is_admin:
        raise PermissionDenied

    try:
        today = timezone.localdate(timezone=ZoneInfo(org.timezone))
    except (ZoneInfoNotFoundError, ValueError):
        today = timezone.localdate()
    month = request.GET.get("month", today.isoformat()[:7])
    try:
        start = date.fromisoformat(month + "-01")
        if month != start.isoformat()[:7]:
            raise ValueError
        previous = start - timedelta(days=1)
        following = (start + timedelta(days=31)).replace(day=1)
    except (ValueError, OverflowError):
        return HttpResponseBadRequest("Mês inválido.")

    entries = Entry.objects.filter(organization=org, date__gte=start, date__lt=following, voided_at=None)
    if corporate:
        entries = entries.filter(Q(owner=None) | Q(kind=Entry.Kind.PROLABORE))
    else:
        entries = entries.filter(owner=request.user)

    destination = f"{reverse('finance')}?scope={scope}&month={month}"
    if pk is not None:
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        if not corporate:
            entries = entries.exclude(kind=Entry.Kind.PROLABORE)
        if not entries.filter(pk=pk).update(voided_by=request.user, voided_at=timezone.now()):
            raise Http404
        return redirect(destination)

    form = EntryForm(
        request.POST if request.method == "POST" else None,
        organization=org, corporate=corporate, month=start,
        initial={"date": today if start <= today < following else start},
    )
    if form.is_valid():
        data = form.cleaned_data
        owner = None if corporate else request.user
        if data["kind"] == Entry.Kind.PROLABORE:
            owner = data["recipient"]
        values = {
            "owner": owner,
            "kind": data["kind"], "amount": data["amount"], "date": data["date"],
            "description": data["description"],
        }
        existing, created = Entry.objects.get_or_create(
            organization=org, created_by=request.user, token=data["token"], defaults=values
        )
        if not created and (
            existing.voided_at or any(getattr(existing, key) != value for key, value in values.items())
        ):
            return HttpResponse("Formulário já utilizado. Reabra o financeiro antes de lançar.", status=409)
        return redirect(destination)

    income = expenses = prolabore_total = Decimal("0")
    entries = entries.select_related("owner")
    for entry in entries:
        transfer = entry.kind == Entry.Kind.PROLABORE
        entry.is_income = entry.kind == Entry.Kind.INCOME or (transfer and not corporate)
        if transfer:
            prolabore_total += entry.amount
        if entry.is_income:
            income += entry.amount
        else:
            expenses += entry.amount
    return render(request, "finance/index.html", {
        "scope": scope, "is_admin": is_admin, "form": form, "entries": entries,
        "income": income, "expenses": expenses, "balance": income - expenses,
        "prolabore_total": prolabore_total, "month": month, "today": today,
        "previous_month": previous.isoformat()[:7], "next_month": following.isoformat()[:7],
    })
