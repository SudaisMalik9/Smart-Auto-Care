
from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Prefetch, Q
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.http import FileResponse

from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsCustomer, IsAdmin, IsWorkshopOwner

from notifications.models import Notification
from notifications.services import create_notification

from .models import (
    Workshop,
    WorkshopModerationLog,
    WorkshopReapprovalRequest,
    WorkshopOwnerApplication,
    WorkshopBranch,
    BranchOperatingHours,
    WorkshopDepartment,
    WorkshopService,
)

from .serializers import (
    WorkshopOwnerApplicationSerializer,
    WorkshopOwnerApplicationReviewSerializer,
    WorkshopSerializer,
    WorkshopBranchSerializer,
    BranchOperatingHoursSerializer,
    WorkshopDepartmentSerializer,
    WorkshopServiceSerializer,
    PublicWorkshopListSerializer,
    PublicWorkshopDetailSerializer,
    PublicWorkshopBranchDetailSerializer,
    PublicWorkshopServiceSerializer,
    WorkshopModerationSerializer,
    WorkshopSuspendSerializer,
    WorkshopReactivateSerializer,
    WorkshopModerationLogSerializer,
    WorkshopReapprovalRequestSerializer,
    WorkshopReapprovalReviewSerializer,
)


# -------------------------------------------------
# WORKSHOP OWNER APPLICATIONS
# -------------------------------------------------

class WorkshopOwnerApplicationListCreateView(generics.ListCreateAPIView):
    serializer_class = WorkshopOwnerApplicationSerializer
    permission_classes = [IsCustomer]
    parser_classes = [MultiPartParser, FormParser]

    def get_queryset(self):
        return WorkshopOwnerApplication.objects.filter(
            applicant=self.request.user
        ).order_by("-created_at")

    @transaction.atomic
    def perform_create(self, serializer):
        application = serializer.save(applicant=self.request.user)

        admins = User.objects.filter(role=User.Role.ADMIN)

        for admin in admins:
            create_notification(
                recipient=admin,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="New workshop owner application",
                message=(
                    f"{application.applicant.username} submitted an application "
                    f"for {application.business_name} in {application.city}."
                ),
            )


class AdminWorkshopApplicationListView(generics.ListAPIView):
    serializer_class = WorkshopOwnerApplicationSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        queryset = WorkshopOwnerApplication.objects.select_related(
            "applicant", "reviewed_by"
        ).all()

        application_status = self.request.query_params.get("status")

        if application_status:
            queryset = queryset.filter(
                status=application_status.upper()
            )
        else:
            queryset = queryset.filter(
                status=WorkshopOwnerApplication.Status.PENDING
            )

        return queryset.order_by("-created_at")


class AdminWorkshopApplicationReviewView(generics.UpdateAPIView):
    serializer_class = WorkshopOwnerApplicationReviewSerializer
    permission_classes = [IsAdmin]
    http_method_names = ["patch", "options", "head"]

    def get_queryset(self):
        return WorkshopOwnerApplication.objects.all()

    @transaction.atomic
    def perform_update(self, serializer):
        application = get_object_or_404(
            WorkshopOwnerApplication.objects.select_for_update(),
            pk=serializer.instance.pk,
        )

        if application.status != WorkshopOwnerApplication.Status.PENDING:
            raise ValidationError(
                "This application has already been reviewed."
            )

        new_status = serializer.validated_data["status"]

        if (
            new_status == WorkshopOwnerApplication.Status.APPROVED
            and application.applicant.role != User.Role.CUSTOMER
        ):
            raise ValidationError(
                "Only customer accounts can be approved as Workshop Owners."
            )

        if new_status == WorkshopOwnerApplication.Status.APPROVED:
            if not application.business_document:
                raise ValidationError(
                    "A business registration document is required."
                )

            if Workshop.objects.filter(owner=application.applicant).exists():
                raise ValidationError(
                    "This applicant already owns a workshop."
                )

        serializer.instance = application
        serializer.save(
            reviewed_by=self.request.user,
            reviewed_at=timezone.now(),
        )

        if new_status == WorkshopOwnerApplication.Status.APPROVED:
            applicant = application.applicant
            applicant.role = User.Role.WORKSHOP_OWNER
            applicant.save(update_fields=["role"])

            workshop = Workshop.objects.create(
                owner=applicant,
                name=application.business_name,
                description=application.description,
                email=application.business_email,
                phone=application.business_phone,
            )

            WorkshopBranch.objects.create(
                workshop=workshop,
                name="Main Branch",
                address=application.business_address,
                city=application.city,
                phone=application.business_phone,
                email=application.business_email,
                is_primary=True,
            )

        applicant = application.applicant

        if new_status == WorkshopOwnerApplication.Status.APPROVED:
            create_notification(
                recipient=applicant,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Workshop application approved",
                message=(
                    f"Your application for {application.business_name} "
                    "has been approved. Your account is now a Workshop Owner."
                ),
            )

        elif new_status == WorkshopOwnerApplication.Status.REJECTED:
            reason = application.admin_note or "No reason provided."

            create_notification(
                recipient=applicant,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Workshop application rejected",
                message=(
                    f"Your application for {application.business_name} "
                    f"was rejected. Reason: {reason}"
                ),
            )


class AdminWorkshopApplicationDocumentView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, pk):
        application = get_object_or_404(
            WorkshopOwnerApplication,
            pk=pk,
        )

        if not application.business_document:
            return Response(
                {"detail": "No document was uploaded."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            file_handle = application.business_document.open("rb")
        except (FileNotFoundError, OSError):
            return Response(
                {"detail": "Document file could not be found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return FileResponse(
            file_handle,
            as_attachment=True,
            filename=application.business_document.name.split("/")[-1],
        )


# -------------------------------------------------
# WORKSHOP CRUD
# -------------------------------------------------

class WorkshopListCreateView(generics.ListCreateAPIView):
    serializer_class = WorkshopSerializer
    permission_classes = [IsWorkshopOwner]

    def get_queryset(self):
        return Workshop.objects.filter(
            owner=self.request.user
        ).order_by("name")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class WorkshopDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = WorkshopSerializer
    permission_classes = [IsWorkshopOwner]
    http_method_names = [
        "get", "put", "patch", "delete", "head", "options",
    ]

    def get_queryset(self):
        return Workshop.objects.filter(owner=self.request.user)

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# -------------------------------------------------
# BRANCH CRUD
# -------------------------------------------------

class WorkshopBranchListCreateView(generics.ListCreateAPIView):
    serializer_class = WorkshopBranchSerializer
    permission_classes = [IsWorkshopOwner]

    def get_workshop(self):
        return get_object_or_404(
            Workshop,
            pk=self.kwargs["workshop_pk"],
            owner=self.request.user,
            is_active=True,
        )

    def get_queryset(self):
        return WorkshopBranch.objects.filter(
            workshop=self.get_workshop(),
            is_active=True,
        ).select_related("workshop").order_by("-is_primary", "name")

    @transaction.atomic
    def perform_create(self, serializer):
        workshop = self.get_workshop()

        first_branch = not WorkshopBranch.objects.filter(
            workshop=workshop
        ).exists()

        make_primary = (
            first_branch
            or serializer.validated_data.get("is_primary", False)
        )

        if make_primary:
            WorkshopBranch.objects.filter(
                workshop=workshop,
                is_primary=True,
            ).update(is_primary=False)

        serializer.save(
            workshop=workshop,
            is_primary=make_primary,
        )


class WorkshopBranchDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = WorkshopBranchSerializer
    permission_classes = [IsWorkshopOwner]
    http_method_names = [
        "get", "put", "patch", "delete", "head", "options",
    ]

    def get_queryset(self):
        return WorkshopBranch.objects.filter(
            workshop__owner=self.request.user,
            workshop__is_active=True,
            is_active=True,
        ).select_related("workshop")

    @transaction.atomic
    def perform_update(self, serializer):
        branch = self.get_object()
        make_primary = serializer.validated_data.get(
            "is_primary", branch.is_primary
        )

        if make_primary:
            WorkshopBranch.objects.filter(
                workshop=branch.workshop,
                is_primary=True,
            ).exclude(pk=branch.pk).update(is_primary=False)

        serializer.save()

    @transaction.atomic
    def perform_destroy(self, instance):
        was_primary = instance.is_primary
        workshop = instance.workshop

        instance.is_active = False
        instance.is_primary = False
        instance.save(
            update_fields=["is_active", "is_primary", "updated_at"]
        )

        if was_primary:
            replacement = WorkshopBranch.objects.filter(
                workshop=workshop,
                is_active=True,
            ).order_by("created_at", "id").first()

            if replacement:
                replacement.is_primary = True
                replacement.save(update_fields=["is_primary"])


# -------------------------------------------------
# BRANCH OPERATING HOURS
# -------------------------------------------------

class BranchOperatingHoursListCreateView(generics.ListCreateAPIView):
    serializer_class = BranchOperatingHoursSerializer
    permission_classes = [IsWorkshopOwner]

    def get_branch(self):
        return get_object_or_404(
            WorkshopBranch,
            pk=self.kwargs["branch_pk"],
            workshop__owner=self.request.user,
            workshop__is_active=True,
            is_active=True,
        )

    def get_queryset(self):
        return BranchOperatingHours.objects.filter(
            branch=self.get_branch()
        ).select_related("branch")

    def perform_create(self, serializer):
        branch = self.get_branch()
        weekday = serializer.validated_data["weekday"]

        if BranchOperatingHours.objects.filter(
            branch=branch, weekday=weekday
        ).exists():
            raise ValidationError(
                "Operating hours for this weekday already exist."
            )

        serializer.save(branch=branch)


class BranchOperatingHoursDetailView(
    generics.RetrieveUpdateDestroyAPIView
):
    serializer_class = BranchOperatingHoursSerializer
    permission_classes = [IsWorkshopOwner]
    http_method_names = [
        "get", "put", "patch", "delete", "head", "options",
    ]

    def get_queryset(self):
        return BranchOperatingHours.objects.filter(
            branch__workshop__owner=self.request.user,
            branch__workshop__is_active=True,
            branch__is_active=True,
        ).select_related("branch")

    def perform_update(self, serializer):
        hours = self.get_object()
        weekday = serializer.validated_data.get(
            "weekday", hours.weekday
        )

        duplicate = BranchOperatingHours.objects.filter(
            branch=hours.branch,
            weekday=weekday,
        ).exclude(pk=hours.pk).exists()

        if duplicate:
            raise ValidationError(
                "Operating hours for this weekday already exist."
            )

        serializer.save()


# -------------------------------------------------
# DEPARTMENT CRUD
# -------------------------------------------------

class WorkshopDepartmentListCreateView(generics.ListCreateAPIView):
    serializer_class = WorkshopDepartmentSerializer
    permission_classes = [IsWorkshopOwner]

    def get_branch(self):
        return get_object_or_404(
            WorkshopBranch,
            pk=self.kwargs["branch_pk"],
            workshop__owner=self.request.user,
            workshop__is_active=True,
            is_active=True,
        )

    def get_queryset(self):
        return WorkshopDepartment.objects.filter(
            branch=self.get_branch(),
            is_active=True,
        ).order_by("name")

    def perform_create(self, serializer):
        serializer.save(branch=self.get_branch())


class WorkshopDepartmentDetailView(
    generics.RetrieveUpdateDestroyAPIView
):
    serializer_class = WorkshopDepartmentSerializer
    permission_classes = [IsWorkshopOwner]
    http_method_names = [
        "get", "put", "patch", "delete", "head", "options",
    ]

    def get_queryset(self):
        return WorkshopDepartment.objects.filter(
            branch__workshop__owner=self.request.user,
            branch__workshop__is_active=True,
            branch__is_active=True,
            is_active=True,
        )

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])


# -------------------------------------------------
# SERVICE CRUD
# -------------------------------------------------

class WorkshopServiceListCreateView(generics.ListCreateAPIView):
    serializer_class = WorkshopServiceSerializer
    permission_classes = [IsWorkshopOwner]

    def get_branch(self):
        return get_object_or_404(
            WorkshopBranch,
            pk=self.kwargs["branch_pk"],
            workshop__owner=self.request.user,
            workshop__is_active=True,
            is_active=True,
        )

    def get_queryset(self):
        return WorkshopService.objects.filter(
            branch=self.get_branch(),
            is_active=True,
        ).select_related("department").order_by("name")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["branch"] = self.get_branch()
        return context

    def perform_create(self, serializer):
        serializer.save(branch=self.get_branch())


class WorkshopServiceDetailView(
    generics.RetrieveUpdateDestroyAPIView
):
    serializer_class = WorkshopServiceSerializer
    permission_classes = [IsWorkshopOwner]
    http_method_names = [
        "get", "put", "patch", "delete", "head", "options",
    ]

    def get_queryset(self):
        return WorkshopService.objects.filter(
            branch__workshop__owner=self.request.user,
            branch__workshop__is_active=True,
            branch__is_active=True,
            is_active=True,
        ).select_related("department", "branch")

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# -------------------------------------------------
# PUBLIC / CUSTOMER WORKSHOP DISCOVERY
# -------------------------------------------------

def _public_branch_prefetches():
    return [
        Prefetch(
            "operating_hours",
            queryset=BranchOperatingHours.objects.order_by("weekday"),
        ),
        Prefetch(
            "departments",
            queryset=WorkshopDepartment.objects.filter(
                is_active=True
            ).order_by("name"),
            to_attr="active_departments",
        ),
        Prefetch(
            "services",
            queryset=WorkshopService.objects.filter(
                is_active=True
            ).select_related("department").order_by("name"),
            to_attr="active_services",
        ),
    ]


def _refresh_expired_suspensions(workshops=None):
    """Auto-lift any timed suspensions whose suspension_until has passed."""
    if workshops is None:
        expired = Workshop.objects.filter(
            is_suspended=True,
            suspension_is_indefinite=False,
            suspension_until__lte=timezone.now(),
        )
        for ws in expired:
            ws.refresh_suspension_status(save=True)
        return

    for ws in workshops:
        ws.refresh_suspension_status(save=True)


class PublicWorkshopListView(generics.ListAPIView):
    serializer_class = PublicWorkshopListSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        _refresh_expired_suspensions()
        active_branches_qs = WorkshopBranch.objects.filter(
            is_active=True
        ).select_related("workshop").prefetch_related(
            *_public_branch_prefetches()
        ).order_by("-is_primary", "name")

        queryset = Workshop.objects.filter(
            is_active=True,
            is_suspended=False,
            branches__is_active=True,
        ).prefetch_related(
            Prefetch(
                "branches",
                queryset=active_branches_qs,
                to_attr="active_branches",
            )
        ).distinct().order_by("name")

        city = (self.request.query_params.get("city") or "").strip()
        service = (self.request.query_params.get("service") or "").strip()
        search = (self.request.query_params.get("search") or "").strip()

        if city:
            queryset = queryset.filter(
                branches__is_active=True,
                branches__city__icontains=city,
            )

        if service:
            queryset = queryset.filter(
                branches__is_active=True,
                branches__services__is_active=True,
                branches__services__name__icontains=service,
            )

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(branches__is_active=True, branches__name__icontains=search)
                | Q(branches__is_active=True, branches__city__icontains=search)
                | Q(
                    branches__is_active=True,
                    branches__address__icontains=search,
                )
                | Q(
                    branches__is_active=True,
                    branches__services__is_active=True,
                    branches__services__name__icontains=search,
                )
            )

        return queryset.distinct()


class PublicWorkshopDetailView(generics.RetrieveAPIView):
    serializer_class = PublicWorkshopDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        _refresh_expired_suspensions()
        active_branches_qs = WorkshopBranch.objects.filter(
            is_active=True
        ).select_related("workshop").prefetch_related(
            *_public_branch_prefetches()
        ).order_by("-is_primary", "name")

        return Workshop.objects.filter(
            is_active=True,
            is_suspended=False,
            branches__is_active=True,
        ).prefetch_related(
            Prefetch(
                "branches",
                queryset=active_branches_qs,
                to_attr="active_branches",
            )
        ).distinct()


class PublicBranchListView(generics.ListAPIView):
    serializer_class = PublicWorkshopBranchDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        _refresh_expired_suspensions()
        queryset = WorkshopBranch.objects.filter(
            is_active=True,
            workshop__is_active=True,
            workshop__is_suspended=False,
        ).select_related("workshop").prefetch_related(
            *_public_branch_prefetches()
        ).order_by("workshop__name", "-is_primary", "name")

        workshop_id = (self.request.query_params.get("workshop") or "").strip()
        city = (self.request.query_params.get("city") or "").strip()
        service = (self.request.query_params.get("service") or "").strip()
        search = (self.request.query_params.get("search") or "").strip()

        if workshop_id:
            if not workshop_id.isdigit():
                raise ValidationError({"workshop": "Provide a valid workshop ID."})
            queryset = queryset.filter(workshop_id=int(workshop_id))

        if city:
            queryset = queryset.filter(city__icontains=city)

        if service:
            queryset = queryset.filter(
                services__is_active=True,
                services__name__icontains=service,
            )

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(city__icontains=search)
                | Q(address__icontains=search)
                | Q(workshop__name__icontains=search)
                | Q(services__is_active=True, services__name__icontains=search)
            )

        return queryset.distinct()


class PublicBranchServiceListView(generics.ListAPIView):
    serializer_class = PublicWorkshopServiceSerializer
    permission_classes = [IsAuthenticated]

    def get_branch(self):
        _refresh_expired_suspensions()
        return get_object_or_404(
            WorkshopBranch,
            pk=self.kwargs["branch_pk"],
            is_active=True,
            workshop__is_active=True,
            workshop__is_suspended=False,
        )

    def get_queryset(self):
        branch = self.get_branch()
        queryset = WorkshopService.objects.filter(
            branch=branch,
            is_active=True,
        ).select_related("department").order_by("name")

        department_id = (
            self.request.query_params.get("department") or ""
        ).strip()
        search = (self.request.query_params.get("search") or "").strip()

        if department_id:
            if not department_id.isdigit():
                raise ValidationError(
                    {"department": "Provide a valid department ID."}
                )
            queryset = queryset.filter(department_id=int(department_id))

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )

        return queryset


class PublicBranchAvailableSlotsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, branch_pk):
        from appointments.models import Appointment
        from staff.models import BranchStaff

        _refresh_expired_suspensions()
        branch = get_object_or_404(
            WorkshopBranch.objects.select_related("workshop"),
            pk=branch_pk,
            is_active=True,
            workshop__is_active=True,
            workshop__is_suspended=False,
        )

        raw_date = (request.query_params.get("date") or "").strip()
        if not raw_date:
            raise ValidationError(
                {"date": "A date query parameter (YYYY-MM-DD) is required."}
            )

        try:
            target_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            raise ValidationError(
                {"date": "Invalid date format. Use YYYY-MM-DD."}
            )

        today = timezone.localdate()
        if target_date < today:
            raise ValidationError(
                {"date": "Choose today or a future date."}
            )

        service = None
        raw_service = (request.query_params.get("service") or "").strip()
        if raw_service:
            if not raw_service.isdigit():
                raise ValidationError({"service": "Provide a valid service ID."})
            service = WorkshopService.objects.select_related("department").filter(
                pk=int(raw_service),
                branch=branch,
                is_active=True,
            ).first()
            if service is None:
                raise ValidationError(
                    {"service": "Selected service is not available at this branch."}
                )

        slot_duration_minutes = (
            service.estimated_duration_minutes if service else 60
        )

        operating_hours = BranchOperatingHours.objects.filter(
            branch=branch,
            weekday=target_date.weekday(),
        ).first()

        if (
            operating_hours is None
            or operating_hours.is_closed
            or not operating_hours.opening_time
            or not operating_hours.closing_time
        ):
            return Response(
                {
                    "branch": branch.id,
                    "workshop_name": branch.workshop.name,
                    "branch_name": branch.name,
                    "date": raw_date,
                    "service": service.id if service else None,
                    "slot_duration_minutes": slot_duration_minutes,
                    "is_closed": True,
                    "capacity": 0,
                    "slots": [],
                }
            )

        mechanics_qs = BranchStaff.objects.filter(
            branch=branch,
            position=BranchStaff.Position.MECHANIC,
            is_active=True,
            user__is_active=True,
        )
        if service and service.department_id:
            dept_mechanics = mechanics_qs.filter(
                departments=service.department_id
            ).distinct().count()
            capacity = dept_mechanics or mechanics_qs.count() or 1
        else:
            capacity = mechanics_qs.count() or 1

        tz = timezone.get_current_timezone()
        day_start = timezone.make_aware(
            datetime.combine(target_date, operating_hours.opening_time),
            tz,
        )
        day_end = timezone.make_aware(
            datetime.combine(target_date, operating_hours.closing_time),
            tz,
        )

        active_statuses = [
            Appointment.Status.PENDING,
            Appointment.Status.CONFIRMED,
            Appointment.Status.ALTERNATIVE_PROPOSED,
            Appointment.Status.CUSTOMER_RESPONSE_REQUIRED,
            Appointment.Status.IN_PROGRESS,
        ]

        day_window_start = timezone.make_aware(
            datetime.combine(target_date, datetime.min.time()),
            tz,
        )
        day_window_end = day_window_start + timedelta(days=1)

        appointments = Appointment.objects.filter(
            branch=branch,
            status__in=active_statuses,
        ).filter(
            Q(
                scheduled_datetime__gte=day_window_start,
                scheduled_datetime__lt=day_window_end,
            )
            | Q(
                scheduled_datetime__isnull=True,
                preferred_datetime__gte=day_window_start,
                preferred_datetime__lt=day_window_end,
            )
        ).select_related("service")

        busy_intervals = []
        for appt in appointments:
            appt_start = appt.scheduled_datetime or appt.preferred_datetime
            appt_duration = (
                appt.service.estimated_duration_minutes
                if appt.service_id
                else 60
            )
            busy_intervals.append(
                (appt_start, appt_start + timedelta(minutes=appt_duration))
            )

        slot_delta = timedelta(minutes=slot_duration_minutes)
        step_delta = timedelta(minutes=min(slot_duration_minutes, 60))
        now = timezone.now()

        slots = []
        cursor = day_start
        while cursor + slot_delta <= day_end:
            slot_end = cursor + slot_delta
            if cursor > now:
                overlapping = sum(
                    1
                    for busy_start, busy_end in busy_intervals
                    if cursor < busy_end and busy_start < slot_end
                )
                remaining = max(capacity - overlapping, 0)
                if remaining > 0:
                    slots.append(
                        {
                            "start_datetime": cursor.isoformat(),
                            "end_datetime": slot_end.isoformat(),
                            "start_time": timezone.localtime(cursor, tz).strftime(
                                "%H:%M"
                            ),
                            "end_time": timezone.localtime(slot_end, tz).strftime(
                                "%H:%M"
                            ),
                            "remaining_capacity": remaining,
                        }
                    )
            cursor += step_delta

        return Response(
            {
                "branch": branch.id,
                "workshop_name": branch.workshop.name,
                "branch_name": branch.name,
                "date": raw_date,
                "service": service.id if service else None,
                "slot_duration_minutes": slot_duration_minutes,
                "is_closed": False,
                "capacity": capacity,
                "slots": slots,
            }
        )


# -------------------------------------------------
# WORKSHOP MODERATION & SUSPENSION
# -------------------------------------------------

class AdminWorkshopModerationListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        workshops = list(
            Workshop.objects.select_related("owner", "suspended_by")
            .all()
            .order_by("name")
        )
        _refresh_expired_suspensions(workshops)
        return Response(
            WorkshopModerationSerializer(workshops, many=True).data
        )


class AdminWorkshopSuspendView(APIView):
    permission_classes = [IsAdmin]

    @transaction.atomic
    def post(self, request, workshop_id):
        workshop = get_object_or_404(
            Workshop.objects.select_for_update(of=("self",)).select_related(
                "owner", "suspended_by"
            ),
            pk=workshop_id,
        )

        serializer = WorkshopSuspendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        reason = serializer.validated_data["reason"]
        indefinite = serializer.validated_data["indefinite"]
        duration = serializer.validated_data.get("duration")
        unit = serializer.validated_data.get("unit", "")

        now = timezone.now()
        if indefinite:
            suspension_until = None
            duration_label = "indefinitely"
        else:
            unit_deltas = {
                "minutes": timedelta(minutes=duration),
                "hours": timedelta(hours=duration),
                "days": timedelta(days=duration),
            }
            suspension_until = now + unit_deltas[unit]
            duration_label = f"for {duration} {unit}"

        workshop.is_suspended = True
        workshop.suspension_reason = reason
        workshop.suspension_is_indefinite = indefinite
        workshop.suspension_until = suspension_until
        workshop.suspended_at = now
        workshop.suspended_by = request.user
        workshop.save(
            update_fields=[
                "is_suspended",
                "suspension_reason",
                "suspension_is_indefinite",
                "suspension_until",
                "suspended_at",
                "suspended_by",
                "updated_at",
            ]
        )

        WorkshopModerationLog.objects.create(
            workshop=workshop,
            action=WorkshopModerationLog.Action.SUSPEND,
            reason=reason,
            indefinite=indefinite,
            duration=duration,
            unit=unit,
            suspension_until=suspension_until,
            performed_by=request.user,
        )

        create_notification(
            recipient=workshop.owner,
            notification_type=Notification.NotificationType.WORKSHOP,
            title="Workshop suspended",
            message=(
                f"Your workshop '{workshop.name}' has been suspended "
                f"{duration_label}. Reason: {reason}"
            ),
            related_url="/workshop-dashboard/",
        )

        return Response(
            {
                "message": "Workshop suspended successfully.",
                "workshop": WorkshopModerationSerializer(workshop).data,
            },
            status=status.HTTP_200_OK,
        )


class AdminWorkshopReactivateView(APIView):
    permission_classes = [IsAdmin]

    @transaction.atomic
    def post(self, request, workshop_id):
        workshop = get_object_or_404(
            Workshop.objects.select_for_update(of=("self",)).select_related(
                "owner", "suspended_by"
            ),
            pk=workshop_id,
        )

        serializer = WorkshopReactivateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = (
            serializer.validated_data.get("reason")
            or "Suspension lifted by admin"
        ).strip()

        workshop.is_suspended = False
        workshop.suspension_reason = ""
        workshop.suspension_is_indefinite = False
        workshop.suspension_until = None
        workshop.suspended_at = None
        workshop.suspended_by = None
        workshop.save(
            update_fields=[
                "is_suspended",
                "suspension_reason",
                "suspension_is_indefinite",
                "suspension_until",
                "suspended_at",
                "suspended_by",
                "updated_at",
            ]
        )

        WorkshopModerationLog.objects.create(
            workshop=workshop,
            action=WorkshopModerationLog.Action.REACTIVATE,
            reason=reason,
            performed_by=request.user,
        )

        WorkshopReapprovalRequest.objects.filter(
            workshop=workshop,
            status=WorkshopReapprovalRequest.Status.PENDING,
        ).update(
            status=WorkshopReapprovalRequest.Status.APPROVED,
            admin_note=reason,
            reviewed_by=request.user,
            reviewed_at=timezone.now(),
        )

        create_notification(
            recipient=workshop.owner,
            notification_type=Notification.NotificationType.WORKSHOP,
            title="Workshop reactivated",
            message=(
                f"The suspension on your workshop '{workshop.name}' has been "
                f"lifted. Note: {reason}"
            ),
            related_url="/workshop-dashboard/",
        )

        return Response(
            {
                "message": "Workshop reactivated successfully.",
                "workshop": WorkshopModerationSerializer(workshop).data,
            },
            status=status.HTTP_200_OK,
        )


class AdminWorkshopModerationHistoryView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, workshop_id):
        workshop = get_object_or_404(Workshop, pk=workshop_id)
        workshop.refresh_suspension_status(save=True)
        logs = workshop.moderation_logs.select_related("performed_by").order_by(
            "-created_at"
        )
        return Response(WorkshopModerationLogSerializer(logs, many=True).data)


class OwnerWorkshopSuspensionStatusView(APIView):
    permission_classes = [IsWorkshopOwner]

    def get(self, request):
        workshops = list(
            Workshop.objects.filter(owner=request.user)
            .select_related("owner", "suspended_by")
            .order_by("name")
        )
        _refresh_expired_suspensions(workshops)
        return Response(
            WorkshopModerationSerializer(workshops, many=True).data
        )


class OwnerWorkshopReapprovalListCreateView(generics.ListCreateAPIView):
    serializer_class = WorkshopReapprovalRequestSerializer
    permission_classes = [IsWorkshopOwner]

    def get_queryset(self):
        return (
            WorkshopReapprovalRequest.objects.filter(
                workshop__owner=self.request.user
            )
            .select_related("workshop", "requested_by", "reviewed_by")
            .order_by("-created_at")
        )

    @transaction.atomic
    def perform_create(self, serializer):
        reapproval = serializer.save(requested_by=self.request.user)

        admins = User.objects.filter(role=User.Role.ADMIN, is_active=True)
        for admin in admins:
            create_notification(
                recipient=admin,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Workshop re-approval requested",
                message=(
                    f"{self.request.user.username} requested re-approval for "
                    f"suspended workshop '{reapproval.workshop.name}'."
                ),
                related_url="/admin-dashboard/",
            )


class AdminWorkshopReapprovalListView(generics.ListAPIView):
    serializer_class = WorkshopReapprovalRequestSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        queryset = WorkshopReapprovalRequest.objects.select_related(
            "workshop", "requested_by", "reviewed_by"
        ).all()

        req_status = (self.request.query_params.get("status") or "").strip().upper()
        if req_status and req_status != "ALL":
            queryset = queryset.filter(status=req_status)
        elif not req_status:
            queryset = queryset.filter(
                status=WorkshopReapprovalRequest.Status.PENDING
            )

        return queryset.order_by("-created_at")


class AdminWorkshopReapprovalReviewView(generics.UpdateAPIView):
    serializer_class = WorkshopReapprovalReviewSerializer
    permission_classes = [IsAdmin]
    http_method_names = ["patch", "options", "head"]

    def get_queryset(self):
        return WorkshopReapprovalRequest.objects.select_related(
            "workshop", "workshop__owner", "requested_by"
        )

    @transaction.atomic
    def perform_update(self, serializer):
        reapproval = get_object_or_404(
            WorkshopReapprovalRequest.objects.select_for_update(
                of=("self",)
            ).select_related("workshop", "workshop__owner"),
            pk=serializer.instance.pk,
        )

        if reapproval.status != WorkshopReapprovalRequest.Status.PENDING:
            raise ValidationError(
                "This re-approval request has already been reviewed."
            )

        new_status = serializer.validated_data["status"]
        admin_note = (serializer.validated_data.get("admin_note") or "").strip()

        serializer.instance = reapproval
        serializer.save(
            admin_note=admin_note,
            reviewed_by=self.request.user,
            reviewed_at=timezone.now(),
        )

        workshop = Workshop.objects.select_for_update().get(
            pk=reapproval.workshop_id
        )

        if new_status == WorkshopReapprovalRequest.Status.APPROVED:
            workshop.is_suspended = False
            workshop.suspension_reason = ""
            workshop.suspension_is_indefinite = False
            workshop.suspension_until = None
            workshop.suspended_at = None
            workshop.suspended_by = None
            workshop.save(
                update_fields=[
                    "is_suspended",
                    "suspension_reason",
                    "suspension_is_indefinite",
                    "suspension_until",
                    "suspended_at",
                    "suspended_by",
                    "updated_at",
                ]
            )

            WorkshopModerationLog.objects.create(
                workshop=workshop,
                action=WorkshopModerationLog.Action.REACTIVATE,
                reason=admin_note or "Re-approval request approved by admin.",
                performed_by=self.request.user,
            )

            create_notification(
                recipient=workshop.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Workshop re-approval approved",
                message=(
                    f"Your re-approval request for '{workshop.name}' has been "
                    "approved and your workshop is now active again."
                ),
                related_url="/workshop-dashboard/",
            )
        else:
            create_notification(
                recipient=workshop.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Workshop re-approval rejected",
                message=(
                    f"Your re-approval request for '{workshop.name}' was "
                    f"rejected. Reason: {admin_note}"
                ),
                related_url="/workshop-dashboard/",
            )
