from django.urls import path

from . import views
from .models import Contact, Deal

urlpatterns = [
    path("", views.index, name="crm"),
    path("contacts/new/", views.edit, {"model": Contact}, name="contact_create"),
    path("contacts/<int:pk>/", views.edit, {"model": Contact}, name="contact_edit"),
    path("deals/new/", views.edit, {"model": Deal}, name="deal_create"),
    path("deals/<int:pk>/", views.edit, {"model": Deal}, name="deal_edit"),
]
