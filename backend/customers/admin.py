
from django.contrib import admin
from .models import CustomerProfile, CustomerVehicle, MaintenanceReminder


class CustomerVehicleInline(admin.TabularInline):
    model = CustomerVehicle
    extra = 0


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "phone", "city", "created_at")
    search_fields = ("user__username", "user__email", "phone")
    inlines = [CustomerVehicleInline]


@admin.register(CustomerVehicle)
class CustomerVehicleAdmin(admin.ModelAdmin):
    list_display = (
        "make",
        "model",
        "year",
        "vehicle_type",
        "current_mileage",
        "customer",
        "registration_number",
        "fuel_type",
        "is_active",
    )
    list_filter = ("vehicle_type", "fuel_type", "transmission", "is_active")
    search_fields = (
        "make",
        "model",
        "registration_number",
        "customer__user__username",
    )


@admin.register(MaintenanceReminder)
class MaintenanceReminderAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "vehicle",
        "due_mileage",
        "due_date",
        "status",
        "last_notified_at",
        "completed_at",
    )
    list_filter = ("status", "created_at")
    search_fields = (
        "title",
        "vehicle__make",
        "vehicle__model",
        "vehicle__registration_number",
        "vehicle__customer__user__username",
    )
    readonly_fields = ("last_notified_at", "completed_at", "created_at", "updated_at")
