
from django.conf import settings
from django.db import models
from django.utils import timezone


class CustomerProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="customer_profile",
        limit_choices_to={"role": "CUSTOMER"},
    )
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Customer: {self.user.username}"


class CustomerVehicle(models.Model):

    class VehicleType(models.TextChoices):
        CAR = "CAR", "Car"
        SUV = "SUV", "SUV"
        TRUCK = "TRUCK", "Truck"
        VAN = "VAN", "Van"
        MOTORCYCLE = "MOTORCYCLE", "Motorcycle"
        OTHER = "OTHER", "Other"

    class FuelType(models.TextChoices):
        PETROL = "PETROL", "Petrol"
        DIESEL = "DIESEL", "Diesel"
        HYBRID = "HYBRID", "Hybrid"
        ELECTRIC = "ELECTRIC", "Electric"
        CNG = "CNG", "CNG"
        LPG = "LPG", "LPG"
        OTHER = "OTHER", "Other"

    class Transmission(models.TextChoices):
        MANUAL = "MANUAL", "Manual"
        AUTOMATIC = "AUTOMATIC", "Automatic"
        CVT = "CVT", "CVT"
        OTHER = "OTHER", "Other"

    customer = models.ForeignKey(
        CustomerProfile,
        on_delete=models.CASCADE,
        related_name="vehicles",
    )
    make = models.CharField(max_length=100)
    model = models.CharField(max_length=100)
    year = models.PositiveSmallIntegerField()
    registration_number = models.CharField(
        max_length=30,
        blank=True,
    )
    vehicle_type = models.CharField(
        max_length=20,
        choices=VehicleType.choices,
        default=VehicleType.CAR,
    )
    current_mileage = models.PositiveIntegerField(default=0)
    color = models.CharField(max_length=50, blank=True)
    fuel_type = models.CharField(
        max_length=10,
        choices=FuelType.choices,
        default=FuelType.PETROL,
    )
    transmission = models.CharField(
        max_length=10,
        choices=Transmission.choices,
        default=Transmission.MANUAL,
    )
    nickname = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["make", "model", "-year"]
        indexes = [
            models.Index(fields=["customer", "is_active"]),
            models.Index(fields=["registration_number"]),
        ]

    def __str__(self):
        return f"{self.year} {self.make} {self.model}"


class MaintenanceReminder(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        DUE = "DUE", "Due"
        OVERDUE = "OVERDUE", "Overdue"
        COMPLETED = "COMPLETED", "Completed"
        DISMISSED = "DISMISSED", "Dismissed"

    vehicle = models.ForeignKey(
        CustomerVehicle,
        on_delete=models.CASCADE,
        related_name="maintenance_reminders",
    )
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    interval_km = models.PositiveIntegerField(null=True, blank=True)
    last_service_mileage = models.PositiveIntegerField(default=0)
    due_mileage = models.PositiveIntegerField(null=True, blank=True)
    warning_threshold_km = models.PositiveIntegerField(default=500)
    due_date = models.DateField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    last_notified_status = models.CharField(max_length=20, blank=True)
    last_notified_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_mileage = models.PositiveIntegerField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["vehicle", "status"],
                name="maint_rem_vehicle_status_idx",
            ),
        ]

    def __str__(self):
        return f"{self.title} - {self.vehicle} ({self.status})"


class VehicleServiceRecord(models.Model):
    """
    Manual vehicle service & oil-change record entered by either the vehicle
    owner (Customer) or an authorized Mechanic / Workshop Staff member after
    servicing the vehicle. Replaces hardware/odometer assumptions with explicit
    service mileage & oil-change dates.
    """

    class ServiceType(models.TextChoices):
        OIL_CHANGE = "OIL_CHANGE", "Oil Change"
        PERIODIC_MAINTENANCE = "PERIODIC_MAINTENANCE", "Periodic Maintenance"
        BRAKE_SERVICE = "BRAKE_SERVICE", "Brake Service"
        GENERAL_REPAIR = "GENERAL_REPAIR", "General Repair"
        OTHER = "OTHER", "Other"

    vehicle = models.ForeignKey(
        CustomerVehicle,
        on_delete=models.CASCADE,
        related_name="service_records",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_vehicle_services",
    )
    branch = models.ForeignKey(
        "workshops.WorkshopBranch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vehicle_service_records",
    )
    repair_job = models.ForeignKey(
        "repairs.RepairJob",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="service_records",
    )
    service_type = models.CharField(
        max_length=40,
        choices=ServiceType.choices,
        default=ServiceType.OIL_CHANGE,
    )
    service_date = models.DateField(default=timezone.localdate)
    service_mileage_km = models.PositiveIntegerField()
    next_service_date = models.DateField(null=True, blank=True)
    next_service_mileage_km = models.PositiveIntegerField(null=True, blank=True)
    oil_type = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-service_date", "-created_at"]
        indexes = [
            models.Index(
                fields=["vehicle", "-service_date"],
                name="veh_svc_rec_veh_date_idx",
            ),
            models.Index(
                fields=["vehicle", "service_type"],
                name="veh_svc_rec_veh_type_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.get_service_type_display()} for {self.vehicle} "
            f"at {self.service_mileage_km} km on {self.service_date}"
        )
