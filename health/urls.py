from django.urls import path
from django.views.decorators.http import require_POST

from . import views
from .models import Event, Menu


urlpatterns = [
    path("", views.index, name="health"),
    path("events/", require_POST(views.index), {"model": Event}, name="health_event_create"),
    path("events/<int:pk>/edit/", views.index, {"model": Event}, name="health_event_edit"),
    path("events/<int:pk>/delete/", views.delete, {"model": Event}, name="health_event_delete"),
    path("menus/", require_POST(views.index), {"model": Menu}, name="health_menu_create"),
    path("menus/<int:pk>/edit/", views.index, {"model": Menu}, name="health_menu_edit"),
    path("menus/<int:pk>/delete/", views.delete, {"model": Menu}, name="health_menu_delete"),
    path("reminders/", views.reminders, name="health_reminders"),
    path("reminders/<int:pk>/confirm/", views.confirm, name="health_reminder_confirm"),
]
