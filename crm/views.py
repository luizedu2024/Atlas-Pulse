from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from organizations.models import OrganizationMembership

from .forms import ContactForm, DealForm
from .models import Contact, Deal, DealNote


def can_edit(request):
    if not request.organization.is_active:
        raise PermissionDenied
    roles = OrganizationMembership.Role
    return request.user.memberships.filter(
        organization=request.organization, is_active=True,
        role__in=[roles.ADMIN, roles.ENGINEER, roles.OPERATOR],
    ).exists()


@login_required
def index(request):
    org = request.organization
    if not org:
        return redirect("onboarding")
    editable = can_edit(request)
    contacts = Contact.objects.filter(organization=org)
    deals = Deal.objects.filter(organization=org, contact__organization=org).select_related("contact")
    q = request.GET.get("q", "").strip()
    if q:
        contacts = contacts.filter(
            Q(name__icontains=q) | Q(company__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q)
        )
        deals = deals.filter(Q(title__icontains=q) | Q(contact__in=contacts))

    try:
        today = timezone.localdate(timezone=ZoneInfo(org.timezone))
    except (ZoneInfoNotFoundError, ValueError):
        today = timezone.localdate()
    columns = {
        key: {"key": key, "label": label, "deals": [], "total": 0}
        for key, label in Deal.Stage.choices
    }
    open_total = due_count = 0
    for deal in deals:
        column = columns[deal.stage]
        column["deals"].append(deal)
        column["total"] += deal.value
        if deal.stage not in (Deal.Stage.WON, Deal.Stage.LOST):
            open_total += deal.value
            if deal.next_follow_up and deal.next_follow_up <= today:
                due_count += 1
    return render(request, "crm/index.html", {
        "contacts": contacts, "columns": list(columns.values()), "q": q,
        "open_total": open_total, "won_total": columns[Deal.Stage.WON]["total"],
        "due_count": due_count, "today": today, "can_edit": editable,
    })


@login_required
@require_http_methods(["GET", "POST"])
def edit(request, model, pk=None):
    org = request.organization
    if not org:
        return redirect("onboarding")
    editable = can_edit(request)
    if request.method == "POST" and request.GET.get("org", str(org.pk)) != str(org.pk):
        raise PermissionDenied
    if not editable and (pk is None or request.method == "POST"):
        raise PermissionDenied
    records = model.objects.filter(organization=org)
    if model is Deal:
        records = records.filter(contact__organization=org)
        form_class = DealForm
        title = "Editar oportunidade" if pk is not None else "Nova oportunidade"
    else:
        form_class = ContactForm
        title = "Editar contato" if pk is not None else "Novo contato"
    instance = get_object_or_404(records, pk=pk) if pk is not None else model(organization=org)
    form = form_class(request.POST if request.method == "POST" else None, instance=instance)
    if not editable:
        title = "Oportunidade" if model is Deal else "Contato"
        form.fields.pop("note", None)
        for field in form.fields.values():
            field.disabled = True
    if form.is_valid():
        with transaction.atomic():
            record = form.save()
            if note := form.cleaned_data.get("note"):
                DealNote.objects.create(deal=record, author=request.user, body=note)
        return redirect("crm")
    notes = instance.notes.select_related("author") if model is Deal and pk is not None else []
    return render(request, "crm/form.html", {
        "form": form, "title": title, "notes": notes, "can_edit": editable,
    })
