from django.urls import path

from .views import ledger

urlpatterns = [
    path("", ledger, name="finance"),
    path("<int:pk>/void/", ledger, name="finance_void"),
]
