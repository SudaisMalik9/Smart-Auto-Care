
import uuid
from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Avg, Count, Prefetch, Q
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.http import FileResponse

from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser, MultiPartParser, FormParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import (
    IsCustomer,
    IsAdmin,
    IsWorkshopOwner,
    IsBranchManager,
    IsWorkshopOwnerOrBranchManager,
)
from accounts.serializers import UserProfileSerializer

from notifications.email import (
    schedule_email_task,
    send_branch_manager_invitation_email,
)
from notifications.models import Notification
from notifications.services import create_notification

from .access import managed_branches_for_user

from .models import (
    Workshop,
    WorkshopModerationLog,
    WorkshopReapprovalRequest,
    WorkshopOwnerApplication,
    WorkshopBranch,
    BranchOperatingHours,
    WorkshopDepartment,
    WorkshopService,
    BranchManagerInvitation,
    BranchRegistrationApplication,
    WorkshopReview,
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
    BranchManagerInvitationSerializer,
    BranchManagerInvitationCreateSerializer,
    BranchManagerInvitationAcceptSerializer,
    BranchManagerInvitationRegisterSerializer,
    BranchManagerInvitationReviewSerializer,
    BranchRegistrationApplicationSerializer,
    BranchRegistrationApplicationReviewSerializer,
    WorkshopReviewSerializer,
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
        suspended_workshops = Workshop.objects.filter(
            owner=self.request.user,
            is_suspended=True,
        )
        for ws in suspended_workshops:
            ws.refresh_suspension_status()
            if ws.is_suspended:
                raise PermissionDenied(
                    "Your workshop account is currently suspended. Resolve your suspension before creating a new workshop."
                )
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
        workshop.refresh_suspension_status()
        if workshop.is_suspended:
            raise PermissionDenied(
                "This workshop is currently suspended and cannot add new branches."
            )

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
    permission_classes = [IsWorkshopOwnerOrBranchManager]
    http_method_names = [
        "get", "put", "patch", "delete", "head", "options",
    ]

    def get_queryset(self):
        return managed_branches_for_user(self.request.user).select_related(
            "workshop", "manager"
        )

    @transaction.atomic
    def perform_update(self, serializer):
        if self.request.user.role != User.Role.WORKSHOP_OWNER:
            raise PermissionDenied(
                "Only the Workshop Owner can update branch details."
            )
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
        if self.request.user.role != User.Role.WORKSHOP_OWNER:
            raise PermissionDenied(
                "Only the Workshop Owner can delete a branch."
            )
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
    permission_classes = [IsWorkshopOwnerOrBranchManager]

    def get_branch(self):
        return get_object_or_404(
            managed_branches_for_user(self.request.user),
            pk=self.kwargs["branch_pk"],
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
    permission_classes = [IsWorkshopOwnerOrBranchManager]
    http_method_names = [
        "get", "put", "patch", "delete", "head", "options",
    ]

    def get_queryset(self):
        return BranchOperatingHours.objects.filter(
            branch__in=managed_branches_for_user(self.request.user)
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
    permission_classes = [IsWorkshopOwnerOrBranchManager]

    def get_branch(self):
        return get_object_or_404(
            managed_branches_for_user(self.request.user),
            pk=self.kwargs["branch_pk"],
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
    permission_classes = [IsWorkshopOwnerOrBranchManager]
    http_method_names = [
        "get", "put", "patch", "delete", "head", "options",
    ]

    def get_queryset(self):
        return WorkshopDepartment.objects.filter(
            branch__in=managed_branches_for_user(self.request.user),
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
    permission_classes = [IsWorkshopOwnerOrBranchManager]

    def get_branch(self):
        return get_object_or_404(
            managed_branches_for_user(self.request.user),
            pk=self.kwargs["branch_pk"],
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
    permission_classes = [IsWorkshopOwnerOrBranchManager]
    http_method_names = [
        "get", "put", "patch", "delete", "head", "options",
    ]

    def get_queryset(self):
        return WorkshopService.objects.filter(
            branch__in=managed_branches_for_user(self.request.user),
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
        ).annotate(
            annotated_avg_rating=Avg("reviews__rating"),
            annotated_review_count=Count("reviews", distinct=True),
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
        ).annotate(
            annotated_avg_rating=Avg("reviews__rating"),
            annotated_review_count=Count("reviews", distinct=True),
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
            .prefetch_related(
                Prefetch(
                    "reapproval_requests",
                    queryset=WorkshopReapprovalRequest.objects.order_by(
                        "-created_at"
                    ),
                    to_attr="_prefetched_reapproval_requests",
                )
            )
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
            .prefetch_related(
                Prefetch(
                    "reapproval_requests",
                    queryset=WorkshopReapprovalRequest.objects.order_by(
                        "-created_at"
                    ),
                    to_attr="_prefetched_reapproval_requests",
                )
            )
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


# -------------------------------------------------
# BRANCH MANAGER INVITATIONS & ADMIN APPROVAL
# -------------------------------------------------

def _parse_invitation_uuid(raw_token):
    try:
        return uuid.UUID(str(raw_token).strip())
    except (ValueError, TypeError, AttributeError):
        return None


def _refresh_expired_manager_invitations(branch=None):
    qs = BranchManagerInvitation.objects.filter(
        status=BranchManagerInvitation.Status.PENDING,
        expires_at__lte=timezone.now(),
    )
    if branch is not None:
        qs = qs.filter(branch=branch)
    qs.update(
        status=BranchManagerInvitation.Status.EXPIRED,
        updated_at=timezone.now(),
    )


class BranchManagerAssignedBranchView(APIView):
    permission_classes = [IsBranchManager]

    def get(self, request):
        from staff.models import BranchStaff

        branch = (
            WorkshopBranch.objects.select_related("workshop", "manager")
            .filter(
                manager=request.user,
                is_active=True,
                workshop__is_active=True,
            )
            .first()
        )
        if branch is None:
            staff = (
                BranchStaff.objects.select_related(
                    "branch", "branch__workshop", "branch__manager"
                )
                .filter(
                    user=request.user,
                    position=BranchStaff.Position.BRANCH_ADMIN,
                    is_active=True,
                    branch__is_active=True,
                    branch__workshop__is_active=True,
                )
                .first()
            )
            if staff is not None:
                branch = staff.branch

        if branch is None:
            return Response(
                {
                    "detail": (
                        "No approved active branch is currently assigned "
                        "to your account."
                    )
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        branch.workshop.refresh_suspension_status(save=True)
        return Response(WorkshopBranchSerializer(branch).data)


class BranchManagerInvitationListCreateView(APIView):
    permission_classes = [IsWorkshopOwner]

    def _get_branch(self, request, branch_id):
        return get_object_or_404(
            WorkshopBranch.objects.select_related("workshop", "manager"),
            pk=branch_id,
            workshop__owner=request.user,
            workshop__is_active=True,
            is_active=True,
        )

    def get(self, request, branch_id):
        branch = self._get_branch(request, branch_id)
        _refresh_expired_manager_invitations(branch=branch)
        invitations = (
            BranchManagerInvitation.objects.filter(branch=branch)
            .select_related(
                "branch", "branch__workshop", "user", "invited_by", "reviewed_by"
            )
            .order_by("-created_at")
        )
        return Response(
            BranchManagerInvitationSerializer(invitations, many=True).data
        )

    @transaction.atomic
    def post(self, request, branch_id):
        branch = self._get_branch(request, branch_id)
        branch.workshop.refresh_suspension_status(save=True)
        if branch.workshop.is_suspended:
            raise ValidationError(
                "Cannot send Branch Manager invitations while the workshop is suspended."
            )

        _refresh_expired_manager_invitations(branch=branch)

        serializer = BranchManagerInvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        if BranchManagerInvitation.objects.filter(
            branch=branch,
            email__iexact=email,
            status__in=[
                BranchManagerInvitation.Status.PENDING,
                BranchManagerInvitation.Status.PENDING_ADMIN_APPROVAL,
            ],
        ).exists():
            raise ValidationError(
                {
                    "email": (
                        "An active Branch Manager invitation already exists "
                        "for this email at this branch."
                    )
                }
            )

        invitation = BranchManagerInvitation.objects.create(
            branch=branch,
            email=email,
            invited_by=request.user,
        )

        invited_by_name = (
            request.user.get_full_name().strip() or request.user.username
        )
        inv_email = invitation.email
        inv_workshop = branch.workshop.name
        inv_branch = branch.name
        inv_token = str(invitation.token)
        inv_expires = invitation.expires_at
        transaction.on_commit(
            lambda: schedule_email_task(
                send_branch_manager_invitation_email,
                recipient_email=inv_email,
                workshop_name=inv_workshop,
                branch_name=inv_branch,
                invited_by_name=invited_by_name,
                acceptance_token=inv_token,
                expires_at=inv_expires,
                task_name=f"bm_invite_email_{invitation.id}",
            )
        )

        existing_user = User.objects.filter(
            email__iexact=email, is_active=True
        ).first()
        if existing_user is not None:
            create_notification(
                recipient=existing_user,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Branch Manager invitation received",
                message=(
                    f"{invited_by_name} invited you to manage {branch.name} "
                    f"at {branch.workshop.name}. Open your invitation email to accept."
                ),
                related_url=f"/branch-manager-invite/{invitation.token}/",
                send_push=True,
                send_email=False,
            )

        serialized = BranchManagerInvitationSerializer(invitation).data
        return Response(
            {
                "message": "Branch Manager invitation sent successfully.",
                "token": str(invitation.token),
                "acceptance_token": str(invitation.token),
                "invitation": serialized,
            },
            status=status.HTTP_201_CREATED,
        )


class BranchManagerInvitationRevokeView(APIView):
    permission_classes = [IsWorkshopOwner]

    @transaction.atomic
    def post(self, request, invitation_id):
        invitation = get_object_or_404(
            BranchManagerInvitation.objects.select_for_update(
                of=("self",)
            ).select_related(
                "branch", "branch__workshop", "user", "invited_by", "reviewed_by"
            ),
            pk=invitation_id,
            branch__workshop__owner=request.user,
        )
        invitation.refresh_expiry(save=True)

        if invitation.status not in (
            BranchManagerInvitation.Status.PENDING,
            BranchManagerInvitation.Status.PENDING_ADMIN_APPROVAL,
        ):
            raise ValidationError(
                "Only pending Branch Manager invitations can be revoked."
            )

        invitation.status = BranchManagerInvitation.Status.REVOKED
        invitation.save(update_fields=["status", "updated_at"])

        return Response(
            {
                "message": "Branch Manager invitation revoked successfully.",
                "invitation": BranchManagerInvitationSerializer(invitation).data,
            },
            status=status.HTTP_200_OK,
        )


class BranchManagerInvitationVerifyView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        raw_token = (request.query_params.get("token") or "").strip()
        parsed_uuid = _parse_invitation_uuid(raw_token)
        if parsed_uuid is None:
            return Response(
                {"detail": "This Branch Manager invitation link is invalid."},
                status=status.HTTP_404_NOT_FOUND,
            )

        invitation = (
            BranchManagerInvitation.objects.select_related(
                "branch", "branch__workshop", "user", "invited_by", "reviewed_by"
            )
            .filter(token=parsed_uuid)
            .first()
        )
        if invitation is None:
            return Response(
                {"detail": "This Branch Manager invitation link is invalid."},
                status=status.HTTP_404_NOT_FOUND,
            )

        invitation.refresh_expiry(save=True)
        account_exists = User.objects.filter(
            email__iexact=invitation.email
        ).exists()
        inv_data = BranchManagerInvitationSerializer(invitation).data
        inv_data["account_exists"] = account_exists

        return Response(
            {
                **inv_data,
                "account_exists": account_exists,
                "invitation": inv_data,
            },
            status=status.HTTP_200_OK,
        )


class BranchManagerInvitationAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = BranchManagerInvitationAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        parsed_uuid = _parse_invitation_uuid(serializer.validated_data["token"])
        if parsed_uuid is None:
            return Response(
                {"detail": "Invalid Branch Manager invitation token."},
                status=status.HTTP_404_NOT_FOUND,
            )

        invitation = (
            BranchManagerInvitation.objects.select_for_update(of=("self",))
            .select_related(
                "branch",
                "branch__workshop",
                "branch__workshop__owner",
                "invited_by",
            )
            .filter(token=parsed_uuid)
            .first()
        )
        if invitation is None:
            return Response(
                {"detail": "Invalid Branch Manager invitation token."},
                status=status.HTTP_404_NOT_FOUND,
            )

        invitation.refresh_expiry(save=True)

        if invitation.status == BranchManagerInvitation.Status.EXPIRED:
            raise ValidationError(
                "This Branch Manager invitation has expired."
            )
        if invitation.status != BranchManagerInvitation.Status.PENDING:
            raise ValidationError(
                f"This invitation can no longer be accepted (status: {invitation.status})."
            )

        if request.user.role in (User.Role.ADMIN, User.Role.WORKSHOP_OWNER):
            raise ValidationError(
                "Admin and Workshop Owner accounts cannot accept Branch Manager invitations."
            )

        if (request.user.email or "").strip().lower() != invitation.email.strip().lower():
            raise ValidationError(
                "Signed-in account email does not match the invited email address."
            )

        if not invitation.branch.is_active or not invitation.branch.workshop.is_active:
            raise ValidationError(
                "The target branch or workshop is no longer active."
            )

        invitation.user = request.user
        invitation.status = BranchManagerInvitation.Status.PENDING_ADMIN_APPROVAL
        invitation.accepted_at = timezone.now()
        invitation.save(
            update_fields=["user", "status", "accepted_at", "updated_at"]
        )

        applicant_label = (
            request.user.get_full_name().strip() or request.user.username
        )
        for admin in User.objects.filter(role=User.Role.ADMIN, is_active=True):
            create_notification(
                recipient=admin,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Branch Manager approval requested",
                message=(
                    f"{applicant_label} ({invitation.email}) accepted a Branch Manager "
                    f"invitation for {invitation.branch.name} at "
                    f"{invitation.branch.workshop.name} and awaits your approval."
                ),
                related_url="/admin-dashboard/",
            )

        create_notification(
            recipient=invitation.branch.workshop.owner,
            notification_type=Notification.NotificationType.WORKSHOP,
            title="Branch Manager invitation accepted",
            message=(
                f"{applicant_label} accepted your Branch Manager invitation for "
                f"{invitation.branch.name}. The request has been sent to Admin for approval."
            ),
            related_url="/workshop-dashboard/",
        )

        return Response(
            {
                "status": invitation.status,
                "message": (
                    "Your account has been verified and linked to the assigned branch. "
                    "Your Branch Manager request has been forwarded for Admin approval."
                ),
                "invitation": BranchManagerInvitationSerializer(invitation).data,
                "user": UserProfileSerializer(request.user).data,
            },
            status=status.HTTP_200_OK,
        )


class BranchManagerInvitationRegisterView(APIView):
    permission_classes = [AllowAny]

    @transaction.atomic
    def post(self, request):
        raw_token = (request.data.get("token") or "").strip()
        parsed_uuid = _parse_invitation_uuid(raw_token)
        if parsed_uuid is None:
            return Response(
                {"detail": "Invalid Branch Manager invitation token."},
                status=status.HTTP_404_NOT_FOUND,
            )

        invitation = (
            BranchManagerInvitation.objects.select_for_update(of=("self",))
            .select_related(
                "branch",
                "branch__workshop",
                "branch__workshop__owner",
                "invited_by",
            )
            .filter(token=parsed_uuid)
            .first()
        )
        if invitation is None:
            return Response(
                {"detail": "Invalid Branch Manager invitation token."},
                status=status.HTTP_404_NOT_FOUND,
            )

        invitation.refresh_expiry(save=True)
        if invitation.status == BranchManagerInvitation.Status.EXPIRED:
            raise ValidationError("This Branch Manager invitation has expired.")
        if invitation.status != BranchManagerInvitation.Status.PENDING:
            raise ValidationError(
                f"This invitation can no longer be used (status: {invitation.status})."
            )

        submitted_email = (request.data.get("email") or "").strip().lower()
        if submitted_email and submitted_email != invitation.email.strip().lower():
            raise ValidationError(
                {"email": "Email must match the invited email address."}
            )

        if User.objects.filter(email__iexact=invitation.email).exists():
            return Response(
                {
                    "detail": (
                        "An account already exists for this email. "
                        "Please sign in with your existing credentials instead."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )

        serializer = BranchManagerInvitationRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if data["email"] != invitation.email.strip().lower():
            raise ValidationError(
                {"email": "Email must match the invited email address."}
            )

        if User.objects.filter(username__iexact=data["username"]).exists():
            raise ValidationError(
                {"username": "A user with that username already exists."}
            )

        if not invitation.branch.is_active or not invitation.branch.workshop.is_active:
            raise ValidationError(
                "The target branch or workshop is no longer active."
            )

        user = User.objects.create_user(
            username=data["username"],
            email=invitation.email.strip().lower(),
            first_name=data["first_name"],
            last_name=data["last_name"],
            password=data["password"],
            role=User.Role.BRANCH_MANAGER,
        )

        invitation.user = user
        invitation.phone = (data.get("phone") or "").strip()
        invitation.status = BranchManagerInvitation.Status.PENDING_ADMIN_APPROVAL
        invitation.accepted_at = timezone.now()
        invitation.save(
            update_fields=[
                "user",
                "phone",
                "status",
                "accepted_at",
                "updated_at",
            ]
        )

        applicant_label = user.get_full_name().strip() or user.username
        for admin in User.objects.filter(role=User.Role.ADMIN, is_active=True):
            create_notification(
                recipient=admin,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Branch Manager approval requested",
                message=(
                    f"{applicant_label} ({invitation.email}) registered via a Branch Manager "
                    f"invitation for {invitation.branch.name} at "
                    f"{invitation.branch.workshop.name} and awaits your approval."
                ),
                related_url="/admin-dashboard/",
            )

        create_notification(
            recipient=invitation.branch.workshop.owner,
            notification_type=Notification.NotificationType.WORKSHOP,
            title="Branch Manager registered — awaiting approval",
            message=(
                f"{applicant_label} created their Branch Manager account for "
                f"{invitation.branch.name}. The request has been sent to Admin for approval."
            ),
            related_url="/workshop-dashboard/",
        )

        return Response(
            {
                "status": invitation.status,
                "message": (
                    "Your Branch Manager account has been created, verified, and forwarded "
                    "to the Administrator for approval."
                ),
                "invitation": BranchManagerInvitationSerializer(invitation).data,
                "user": UserProfileSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminBranchManagerInvitationListView(generics.ListAPIView):
    serializer_class = BranchManagerInvitationSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        _refresh_expired_manager_invitations()
        queryset = BranchManagerInvitation.objects.select_related(
            "branch",
            "branch__workshop",
            "user",
            "invited_by",
            "reviewed_by",
        ).all()

        req_status = (self.request.query_params.get("status") or "").strip().upper()
        if req_status and req_status != "ALL":
            queryset = queryset.filter(status=req_status)
        elif not req_status:
            queryset = queryset.filter(
                status=BranchManagerInvitation.Status.PENDING_ADMIN_APPROVAL
            )

        return queryset.order_by("-created_at")


class AdminBranchManagerInvitationReviewView(generics.UpdateAPIView):
    serializer_class = BranchManagerInvitationReviewSerializer
    permission_classes = [IsAdmin]
    http_method_names = ["patch", "options", "head"]

    def get_queryset(self):
        return BranchManagerInvitation.objects.select_related(
            "branch",
            "branch__workshop",
            "branch__workshop__owner",
            "user",
            "invited_by",
            "reviewed_by",
        )

    @transaction.atomic
    def patch(self, request, *args, **kwargs):
        from staff.models import BranchStaff

        invitation = get_object_or_404(
            BranchManagerInvitation.objects.select_for_update(
                of=("self",)
            ).select_related(
                "branch",
                "branch__workshop",
                "branch__workshop__owner",
                "user",
                "invited_by",
                "reviewed_by",
            ),
            pk=kwargs["pk"],
        )

        if invitation.status != BranchManagerInvitation.Status.PENDING_ADMIN_APPROVAL:
            raise ValidationError(
                "Only invitations awaiting Admin approval can be reviewed."
            )

        if invitation.user is None:
            raise ValidationError(
                "No user account is linked to this Branch Manager invitation."
            )

        serializer = self.get_serializer(
            invitation, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data["status"]
        admin_note = (serializer.validated_data.get("admin_note") or "").strip()

        manager_user = invitation.user
        branch = invitation.branch

        if new_status == BranchManagerInvitation.Status.APPROVED:
            if manager_user.role in (
                User.Role.ADMIN,
                User.Role.WORKSHOP_OWNER,
            ):
                raise ValidationError(
                    "Admin and Workshop Owner accounts cannot be converted to Branch Managers."
                )

            if not branch.is_active or not branch.workshop.is_active:
                raise ValidationError(
                    "The target branch or workshop is inactive."
                )

            if manager_user.role != User.Role.BRANCH_MANAGER:
                manager_user.role = User.Role.BRANCH_MANAGER
                manager_user.save(update_fields=["role"])

            branch.manager = manager_user
            branch.save(update_fields=["manager", "updated_at"])

            BranchStaff.objects.update_or_create(
                branch=branch,
                user=manager_user,
                defaults={
                    "position": BranchStaff.Position.BRANCH_ADMIN,
                    "is_active": True,
                },
            )

        invitation.status = new_status
        invitation.admin_note = admin_note
        invitation.reviewed_by = request.user
        invitation.reviewed_at = timezone.now()
        invitation.save(
            update_fields=[
                "status",
                "admin_note",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            ]
        )

        manager_label = (
            manager_user.get_full_name().strip() or manager_user.username
        )
        if new_status == BranchManagerInvitation.Status.APPROVED:
            create_notification(
                recipient=manager_user,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Branch Manager account approved",
                message=(
                    f"Your Branch Manager assignment for {branch.name} at "
                    f"{branch.workshop.name} has been approved. You can now sign in "
                    "to open your Branch Manager Dashboard."
                ),
                related_url="/branch-manager-dashboard/",
            )
            create_notification(
                recipient=branch.workshop.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Branch Manager approved",
                message=(
                    f"{manager_label} has been approved by Admin and linked as "
                    f"Branch Manager for {branch.name}."
                ),
                related_url="/workshop-dashboard/",
            )
        else:
            create_notification(
                recipient=manager_user,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Branch Manager request rejected",
                message=(
                    f"Your Branch Manager request for {branch.name} at "
                    f"{branch.workshop.name} was rejected. Reason: {admin_note}"
                ),
                related_url="/login/",
            )
            create_notification(
                recipient=branch.workshop.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Branch Manager request rejected",
                message=(
                    f"Admin rejected the Branch Manager request for {manager_label} "
                    f"at {branch.name}. Reason: {admin_note}"
                ),
                related_url="/workshop-dashboard/",
            )

        return Response(
            BranchManagerInvitationSerializer(invitation).data,
            status=status.HTTP_200_OK,
        )


# -------------------------------------------------
# BRANCH REGISTRATION APPLICATIONS & ADMIN REVIEW
# -------------------------------------------------

class BranchRegistrationApplicationListCreateView(generics.ListCreateAPIView):
    serializer_class = BranchRegistrationApplicationSerializer
    permission_classes = [IsWorkshopOwner]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def _get_scoped_workshop(self):
        workshop_pk = self.kwargs.get("workshop_pk")
        if workshop_pk is None:
            return None
        return get_object_or_404(
            Workshop,
            pk=workshop_pk,
            owner=self.request.user,
            is_active=True,
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        workshop = self._get_scoped_workshop()
        if workshop is not None:
            context["workshop"] = workshop
        return context

    def get_queryset(self):
        queryset = (
            BranchRegistrationApplication.objects.filter(
                workshop__owner=self.request.user
            )
            .select_related(
                "workshop",
                "submitted_by",
                "existing_manager",
                "reviewed_by",
                "created_branch",
            )
            .order_by("-created_at")
        )
        workshop = self._get_scoped_workshop()
        if workshop is not None:
            queryset = queryset.filter(workshop=workshop)
        return queryset

    @transaction.atomic
    def perform_create(self, serializer):
        application = serializer.save(submitted_by=self.request.user)

        for admin in User.objects.filter(role=User.Role.ADMIN, is_active=True):
            create_notification(
                recipient=admin,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="New branch registration application",
                message=(
                    f"{self.request.user.username} submitted a branch registration "
                    f"application for '{application.name}' ({application.city}) "
                    f"under {application.workshop.name}."
                ),
                related_url="/admin-dashboard/",
            )


class AdminBranchRegistrationListView(generics.ListAPIView):
    serializer_class = BranchRegistrationApplicationSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        queryset = BranchRegistrationApplication.objects.select_related(
            "workshop",
            "submitted_by",
            "existing_manager",
            "reviewed_by",
            "created_branch",
        ).all()

        req_status = (self.request.query_params.get("status") or "").strip().upper()
        if req_status and req_status != "ALL":
            queryset = queryset.filter(status=req_status)
        elif not req_status:
            queryset = queryset.filter(
                status=BranchRegistrationApplication.Status.PENDING
            )

        return queryset.order_by("-created_at")


class AdminBranchRegistrationReviewView(generics.UpdateAPIView):
    serializer_class = BranchRegistrationApplicationReviewSerializer
    permission_classes = [IsAdmin]
    http_method_names = ["patch", "options", "head"]

    def get_queryset(self):
        return BranchRegistrationApplication.objects.select_related(
            "workshop",
            "workshop__owner",
            "submitted_by",
            "existing_manager",
            "reviewed_by",
            "created_branch",
        )

    @transaction.atomic
    def patch(self, request, *args, **kwargs):
        from staff.models import BranchStaff

        application = get_object_or_404(
            BranchRegistrationApplication.objects.select_for_update(
                of=("self",)
            ).select_related(
                "workshop",
                "workshop__owner",
                "submitted_by",
                "existing_manager",
                "reviewed_by",
                "created_branch",
            ),
            pk=kwargs["pk"],
        )

        if application.status != BranchRegistrationApplication.Status.PENDING:
            raise ValidationError(
                "This branch registration application has already been reviewed."
            )

        serializer = self.get_serializer(
            application, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data["status"]
        admin_note = (serializer.validated_data.get("admin_note") or "").strip()

        created_branch = None
        assigned_manager = None

        if new_status == BranchRegistrationApplication.Status.APPROVED:
            workshop = Workshop.objects.select_for_update().get(
                pk=application.workshop_id
            )
            if not workshop.is_active:
                raise ValidationError("The parent workshop is inactive.")

            if WorkshopBranch.objects.filter(
                workshop=workshop,
                name__iexact=application.name,
            ).exists():
                raise ValidationError(
                    "A branch with this name already exists in the workshop."
                )

            if (
                application.manager_mode
                == BranchRegistrationApplication.ManagerMode.EXISTING
                and application.existing_manager is not None
            ):
                candidate = application.existing_manager
                if candidate.role in (
                    User.Role.ADMIN,
                    User.Role.WORKSHOP_OWNER,
                ):
                    raise ValidationError(
                        "Admin and Workshop Owner accounts cannot be assigned as Branch Managers."
                    )
                if candidate.role != User.Role.BRANCH_MANAGER:
                    candidate.role = User.Role.BRANCH_MANAGER
                    candidate.save(update_fields=["role"])
                assigned_manager = candidate

            elif (
                application.manager_mode
                == BranchRegistrationApplication.ManagerMode.NEW
            ):
                if User.objects.filter(
                    username__iexact=application.manager_username
                ).exists():
                    raise ValidationError(
                        "Requested Branch Manager username is already taken."
                    )
                if User.objects.filter(
                    email__iexact=application.manager_email
                ).exists():
                    raise ValidationError(
                        "Requested Branch Manager email is already registered."
                    )
                if not application.manager_password_hash:
                    raise ValidationError(
                        "Branch Manager credentials are missing from this application."
                    )
                assigned_manager = User(
                    username=application.manager_username,
                    email=application.manager_email.strip().lower(),
                    first_name=application.manager_first_name,
                    last_name=application.manager_last_name,
                    role=User.Role.BRANCH_MANAGER,
                    password=application.manager_password_hash,
                    is_active=True,
                )
                assigned_manager.save()

            first_branch = not WorkshopBranch.objects.filter(
                workshop=workshop
            ).exists()
            make_primary = first_branch or application.is_primary
            if make_primary:
                WorkshopBranch.objects.filter(
                    workshop=workshop,
                    is_primary=True,
                ).update(is_primary=False)

            created_branch = WorkshopBranch.objects.create(
                workshop=workshop,
                manager=assigned_manager,
                name=application.name,
                description=application.description,
                address=application.address,
                city=application.city,
                phone=application.phone,
                email=application.email,
                is_primary=make_primary,
                is_active=True,
            )

            if assigned_manager is not None:
                BranchStaff.objects.update_or_create(
                    branch=created_branch,
                    user=assigned_manager,
                    defaults={
                        "position": BranchStaff.Position.BRANCH_ADMIN,
                        "is_active": True,
                    },
                )

        application.status = new_status
        application.admin_note = admin_note
        application.reviewed_by = request.user
        application.reviewed_at = timezone.now()
        application.created_branch = created_branch
        application.manager_password_hash = ""
        application.save(
            update_fields=[
                "status",
                "admin_note",
                "reviewed_by",
                "reviewed_at",
                "created_branch",
                "manager_password_hash",
                "updated_at",
            ]
        )

        if new_status == BranchRegistrationApplication.Status.APPROVED:
            create_notification(
                recipient=application.workshop.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Branch registration approved",
                message=(
                    f"Your branch '{application.name}' ({application.city}) under "
                    f"{application.workshop.name} has been approved and activated."
                ),
                related_url="/workshop-dashboard/",
            )
            if assigned_manager is not None:
                create_notification(
                    recipient=assigned_manager,
                    notification_type=Notification.NotificationType.WORKSHOP,
                    title="Assigned as Branch Manager",
                    message=(
                        f"You have been assigned as Branch Manager for "
                        f"'{created_branch.name}' at {application.workshop.name}. "
                        "Sign in to open your Branch Manager Dashboard."
                    ),
                    related_url="/branch-manager-dashboard/",
                )
        else:
            create_notification(
                recipient=application.workshop.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Branch registration rejected",
                message=(
                    f"Your branch registration for '{application.name}' was rejected. "
                    f"Reason: {admin_note}"
                ),
                related_url="/workshop-dashboard/",
            )

        return Response(
            BranchRegistrationApplicationSerializer(application).data,
            status=status.HTTP_200_OK,
        )


class AdminBranchRegistrationDocumentView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, pk):
        application = get_object_or_404(
            BranchRegistrationApplication,
            pk=pk,
        )

        if not application.branch_document:
            return Response(
                {"detail": "No document was uploaded."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            file_handle = application.branch_document.open("rb")
        except (FileNotFoundError, OSError):
            return Response(
                {"detail": "Document file could not be found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return FileResponse(
            file_handle,
            as_attachment=True,
            filename=application.branch_document.name.split("/")[-1],
        )


# -------------------------------------------------
# WORKSHOP REVIEWS & RATINGS
# -------------------------------------------------


class WorkshopReviewListCreateView(APIView):
    """
    GET  /api/workshops/<workshop_pk>/reviews/
    GET  /api/workshops/public/<workshop_pk>/reviews/
    POST /api/workshops/<workshop_pk>/reviews/

    Publicly readable workshop ratings summary + reviews.
    Creation is restricted to authenticated CUSTOMER users with a genuine
    completed Appointment or completed RepairJob at this workshop that has not
    already been reviewed.
    """

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated()]

    def _get_workshop(self, workshop_pk):
        return get_object_or_404(
            Workshop.objects.select_related("owner"),
            pk=workshop_pk,
            is_active=True,
        )

    def get(self, request, workshop_pk):
        workshop = self._get_workshop(workshop_pk)
        reviews_qs = WorkshopReview.objects.filter(
            workshop=workshop
        ).select_related(
            "workshop",
            "branch",
            "customer",
            "customer__user",
        )
        branch_id = request.query_params.get("branch")
        if branch_id:
            if not str(branch_id).isdigit():
                raise ValidationError(
                    {"branch": "Branch ID must be a valid integer."}
                )
            reviews_qs = reviews_qs.filter(branch_id=int(branch_id))

        stats = reviews_qs.aggregate(
            avg_rating=Avg("rating"),
            review_count=Count("id"),
        )
        avg_val = stats["avg_rating"]
        return Response(
            {
                "workshop_id": workshop.id,
                "workshop_name": workshop.name,
                "average_rating": (
                    round(float(avg_val), 2) if avg_val is not None else None
                ),
                "review_count": int(stats["review_count"] or 0),
                "reviews": WorkshopReviewSerializer(reviews_qs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )

    @transaction.atomic
    def post(self, request, workshop_pk):
        if request.user.role != User.Role.CUSTOMER:
            raise PermissionDenied("Only customers can submit workshop reviews.")

        from appointments.models import Appointment
        from customers.models import CustomerProfile
        from repairs.models import RepairJob

        customer = CustomerProfile.objects.filter(user=request.user).first()
        if customer is None:
            raise PermissionDenied("Customer profile not found.")

        workshop = self._get_workshop(workshop_pk)
        serializer = WorkshopReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        appointment = serializer.validated_data.get("appointment")
        repair_job = serializer.validated_data.get("repair_job")
        supplied_branch = serializer.validated_data.get("branch")

        if supplied_branch is not None and supplied_branch.workshop_id != workshop.id:
            raise ValidationError(
                {"branch": "Selected branch does not belong to this workshop."}
            )

        if appointment is not None:
            if (
                appointment.customer_id != customer.id
                or appointment.branch.workshop_id != workshop.id
            ):
                raise PermissionDenied(
                    "You can only review your own completed service at this workshop."
                )
            if appointment.status != Appointment.Status.COMPLETED:
                raise ValidationError(
                    {
                        "appointment": (
                            "Only completed appointments are eligible for a review."
                        )
                    }
                )

        if repair_job is not None:
            if (
                repair_job.customer_id != customer.id
                or repair_job.branch.workshop_id != workshop.id
            ):
                raise PermissionDenied(
                    "You can only review your own completed repair at this workshop."
                )
            if repair_job.status != RepairJob.Status.COMPLETED:
                raise ValidationError(
                    {
                        "repair_job": (
                            "Only completed repair jobs are eligible for a review."
                        )
                    }
                )

        if appointment is not None and repair_job is not None:
            if repair_job.appointment_id != appointment.id:
                raise ValidationError(
                    {
                        "repair_job": (
                            "The selected repair job does not belong to the "
                            "selected appointment."
                        )
                    }
                )

        if appointment is not None or repair_job is not None:
            if (
                repair_job is not None
                and appointment is None
                and repair_job.appointment_id
            ):
                appointment = repair_job.appointment
            elif appointment is not None and repair_job is None:
                repair_job = (
                    RepairJob.objects.filter(appointment=appointment)
                    .select_related("branch")
                    .first()
                )

            if appointment is not None:
                list(
                    Appointment.objects.select_for_update()
                    .filter(pk=appointment.pk)
                    .values_list("pk", flat=True)
                )
            if repair_job is not None:
                list(
                    RepairJob.objects.select_for_update()
                    .filter(pk=repair_job.pk)
                    .values_list("pk", flat=True)
                )

            dup_q = Q()
            if appointment is not None:
                dup_q |= Q(appointment=appointment) | Q(
                    repair_job__appointment=appointment
                )
            if repair_job is not None:
                dup_q |= Q(repair_job=repair_job)
                if repair_job.appointment_id:
                    dup_q |= Q(appointment_id=repair_job.appointment_id)

            if dup_q and WorkshopReview.objects.filter(dup_q).exists():
                error_field = (
                    "repair_job"
                    if serializer.validated_data.get("repair_job") is not None
                    and serializer.validated_data.get("appointment") is None
                    else "appointment"
                )
                raise ValidationError(
                    {
                        error_field: (
                            "You have already submitted a review for this service."
                        )
                    }
                )

            service_branch = (
                repair_job.branch if repair_job is not None else appointment.branch
            )
            if supplied_branch is not None and supplied_branch.id != service_branch.id:
                raise ValidationError(
                    {
                        "branch": (
                            "Selected branch must match the branch where the "
                            "service was completed."
                        )
                    }
                )
            branch = service_branch
        else:
            eligible_jobs_qs = (
                RepairJob.objects.filter(
                    customer=customer,
                    branch__workshop=workshop,
                    status=RepairJob.Status.COMPLETED,
                    review__isnull=True,
                )
                .filter(
                    Q(appointment__isnull=True) | Q(appointment__review__isnull=True)
                )
                .select_related("branch", "appointment")
                .order_by("-completed_at", "-created_at")
            )
            eligible_appts_qs = (
                Appointment.objects.filter(
                    customer=customer,
                    branch__workshop=workshop,
                    status=Appointment.Status.COMPLETED,
                    review__isnull=True,
                )
                .filter(
                    Q(repair_job__isnull=True) | Q(repair_job__review__isnull=True)
                )
                .select_related("branch")
                .order_by("-updated_at", "-created_at")
            )

            if supplied_branch is not None:
                eligible_job = eligible_jobs_qs.filter(branch=supplied_branch).first()
                eligible_appt = (
                    None
                    if eligible_job is not None
                    else eligible_appts_qs.filter(branch=supplied_branch).first()
                )
                if eligible_job is None and eligible_appt is None:
                    if eligible_jobs_qs.exists() or eligible_appts_qs.exists():
                        raise ValidationError(
                            {
                                "branch": (
                                    "Selected branch must match the branch where "
                                    "the service was completed."
                                )
                            }
                        )
                    raise PermissionDenied(
                        "Only customers with a completed, unreviewed service at this "
                        "workshop can submit a review."
                    )
            else:
                eligible_job = eligible_jobs_qs.first()
                eligible_appt = (
                    None if eligible_job is not None else eligible_appts_qs.first()
                )

            if eligible_job is not None:
                repair_job = eligible_job
                appointment = eligible_job.appointment
                branch = eligible_job.branch
            elif eligible_appt is not None:
                appointment = eligible_appt
                repair_job = (
                    RepairJob.objects.filter(appointment=eligible_appt)
                    .select_related("branch")
                    .first()
                )
                branch = eligible_appt.branch
            else:
                raise PermissionDenied(
                    "Only customers with a completed, unreviewed service at this "
                    "workshop can submit a review."
                )

        review = serializer.save(
            workshop=workshop,
            branch=branch,
            customer=customer,
            appointment=appointment,
            repair_job=repair_job,
        )

        create_notification(
            recipient=workshop.owner,
            notification_type=Notification.NotificationType.WORKSHOP,
            title="New workshop review received",
            message=(
                f"{request.user.username} rated {workshop.name} "
                f"{review.rating}/5 stars."
            ),
            related_url=f"/workshops/{workshop.id}/reviews/",
            send_push=True,
            send_email=False,
        )
        if (
            branch is not None
            and branch.manager_id
            and branch.manager_id != workshop.owner_id
            and branch.manager.is_active
        ):
            create_notification(
                recipient=branch.manager,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="New branch review received",
                message=(
                    f"{request.user.username} rated {branch.name} "
                    f"{review.rating}/5 stars."
                ),
                related_url=f"/workshops/{workshop.id}/reviews/",
                send_push=True,
                send_email=False,
            )

        return Response(
            WorkshopReviewSerializer(review).data,
            status=status.HTTP_201_CREATED,
        )


class WorkshopReviewDetailView(APIView):
    """
    GET    /api/workshops/reviews/<pk>/  — Publicly readable
    PATCH  /api/workshops/reviews/<pk>/  — Author customer only (rating/comment)
    DELETE /api/workshops/reviews/<pk>/  — Author customer or Admin only
    """

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated()]

    def _get_review(self, pk):
        return get_object_or_404(
            WorkshopReview.objects.select_related(
                "workshop",
                "branch",
                "customer",
                "customer__user",
            ),
            pk=pk,
        )

    def get(self, request, pk):
        review = self._get_review(pk)
        return Response(WorkshopReviewSerializer(review).data)

    @transaction.atomic
    def patch(self, request, pk):
        review = self._get_review(pk)
        if (
            request.user.role != User.Role.CUSTOMER
            or review.customer.user_id != request.user.id
        ):
            raise PermissionDenied(
                "Only the customer who wrote this review can edit it."
            )
        allowed_fields = {"rating", "comment"}
        payload = {
            key: value
            for key, value in request.data.items()
            if key in allowed_fields
        }
        serializer = WorkshopReviewSerializer(
            review,
            data=payload,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return Response(WorkshopReviewSerializer(updated).data)

    @transaction.atomic
    def delete(self, request, pk):
        review = self._get_review(pk)
        is_author = (
            request.user.role == User.Role.CUSTOMER
            and review.customer.user_id == request.user.id
        )
        is_admin = request.user.role == User.Role.ADMIN
        if not (is_author or is_admin):
            raise PermissionDenied(
                "Only the review author or an Admin can delete this review."
            )
        review.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
