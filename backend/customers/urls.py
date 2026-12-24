
from django.urls import path

from .views import (
    CustomerProfileView,
    CustomerVehicleListCreateView,
    CustomerVehicleDetailView,
    CustomerVehicleDeleteView,
    MaintenanceReminderListCreateView,
    MaintenanceReminderDetailView,
    MaintenanceReminderCompleteView,
    MaintenanceReminderCheckView,
)

urlpatterns = [
    path(
        "profile/",
        CustomerProfileView.as_view(),
        name="customer-profile",
    ),
    path(
        "vehicles/",
        CustomerVehicleListCreateView.as_view(),
        name="customer-vehicles",
    ),
    path(
        "vehicles/<int:pk>/",
        CustomerVehicleDetailView.as_view(),
        name="customer-vehicle-detail",
    ),
    path(
        "vehicles/<int:pk>/delete/",
        CustomerVehicleDeleteView.as_view(),
        name="customer-vehicle-delete",
    ),
    path(
        "reminders/",
        MaintenanceReminderListCreateView.as_view(),
        name="customer-maintenance-reminders",
    ),
    path(
        "reminders/check/",
        MaintenanceReminderCheckView.as_view(),
        name="customer-maintenance-reminder-check",
    ),
    path(
        "reminders/<int:pk>/",
        MaintenanceReminderDetailView.as_view(),
        name="customer-maintenance-reminder-detail",
    ),
    path(
        "reminders/<int:pk>/complete/",
        MaintenanceReminderCompleteView.as_view(),
        name="customer-maintenance-reminder-complete",
    ),
]
