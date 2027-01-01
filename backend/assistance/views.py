
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from customers.models import CustomerProfile
from notifications.models import Notification
from notifications.services import create_notification
from staff.models import BranchStaff, MechanicProfile
from workshops.access import managed_branches_for_user
from workshops.models import WorkshopBranch

from .models import AssistanceCategory, AssistanceRequest
from .serializers import (
    AssistanceCategorySerializer,
    AssistanceRequestSerializer,
)


Role = User.Role


class AssistanceCategoryListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        categories = AssistanceCategory.objects.filter(is_active=True)
        serializer = AssistanceCategorySerializer(categories, many=True)
        return Response(serializer.data)


class AssistanceRequestListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role == Role.CUSTOMER:
            requests = AssistanceRequest.objects.filter(
                customer__user=request.user
            )
        elif request.user.role == Role.MECHANIC:
            mechanic_branch_ids = BranchStaff.objects.filter(
                user=request.user,
                position=BranchStaff.Position.MECHANIC,
                is_active=True,
                branch__is_active=True,
                branch__workshop__is_active=True,
            ).values_list("branch_id", flat=True)
            requests = AssistanceRequest.objects.filter(
                Q(mechanic__user=request.user)
                | Q(
                    status=AssistanceRequest.Status.REQUESTED,
                    mechanic__isnull=True,
                    branch_id__in=mechanic_branch_ids,
                )
            )
        elif request.user.role == Role.WORKSHOP_OWNER:
            requests = AssistanceRequest.objects.filter(
                branch__workshop__owner=request.user
            )
        elif request.user.role == Role.BRANCH_MANAGER:
            requests = AssistanceRequest.objects.filter(
                branch__in=managed_branches_for_user(request.user)
            )
        elif request.user.role == Role.ADMIN:
            requests = AssistanceRequest.objects.all()
        else:
            requests = AssistanceRequest.objects.none()

        branch_id = request.query_params.get("branch")
        if branch_id:
            if not str(branch_id).isdigit():
                raise ValidationError(
                    {"branch": "Branch ID must be a valid integer."}
                )
            requests = requests.filter(branch_id=int(branch_id))

        requests = requests.select_related(
            "customer",
            "customer__user",
            "vehicle",
            "category",
            "branch",
            "branch__workshop",
            "mechanic",
            "mechanic__user",
        )
        serializer = AssistanceRequestSerializer(requests, many=True)
        return Response(serializer.data)

    def post(self, request):
        if request.user.role != Role.CUSTOMER:
            return Response(
                {"detail": "Only customers can create help requests."},
                status=status.HTTP_403_FORBIDDEN,
            )

        customer = get_object_or_404(
            CustomerProfile,
            user=request.user,
        )

        serializer = AssistanceRequestSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        assistance_request = serializer.save(customer=customer)

        return Response(
            AssistanceRequestSerializer(assistance_request).data,
            status=status.HTTP_201_CREATED,
        )


class AssistanceRequestDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        if request.user.role == Role.CUSTOMER:
            queryset = AssistanceRequest.objects.filter(
                customer__user=request.user
            )
        elif request.user.role == Role.MECHANIC:
            mechanic_branch_ids = BranchStaff.objects.filter(
                user=request.user,
                position=BranchStaff.Position.MECHANIC,
                is_active=True,
                branch__is_active=True,
                branch__workshop__is_active=True,
            ).values_list("branch_id", flat=True)
            queryset = AssistanceRequest.objects.filter(
                Q(mechanic__user=request.user)
                | Q(
                    status=AssistanceRequest.Status.REQUESTED,
                    mechanic__isnull=True,
                    branch_id__in=mechanic_branch_ids,
                )
            )
        elif request.user.role == Role.WORKSHOP_OWNER:
            queryset = AssistanceRequest.objects.filter(
                branch__workshop__owner=request.user
            )
        elif request.user.role == Role.BRANCH_MANAGER:
            queryset = AssistanceRequest.objects.filter(
                branch__in=managed_branches_for_user(request.user)
            )
        elif request.user.role == Role.ADMIN:
            queryset = AssistanceRequest.objects.all()
        else:
            queryset = AssistanceRequest.objects.none()

        queryset = queryset.select_related(
            "customer",
            "customer__user",
            "vehicle",
            "category",
            "branch",
            "branch__workshop",
            "mechanic",
            "mechanic__user",
        )
        assistance_request = get_object_or_404(queryset, pk=pk)

        serializer = AssistanceRequestSerializer(assistance_request)
        return Response(serializer.data)


class AvailableMechanicsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != Role.CUSTOMER:
            return Response(
                {"detail": "Only customers can view available mechanics."},
                status=status.HTTP_403_FORBIDDEN,
            )

        branch_id = request.query_params.get("branch")

        if not branch_id or not str(branch_id).isdigit():
            raise ValidationError({"branch": "A valid branch ID is required."})

        branch = get_object_or_404(
            WorkshopBranch,
            pk=int(branch_id),
            is_active=True,
            workshop__is_active=True,
        )

        mechanics = MechanicProfile.objects.filter(
            is_available=True,
            user__role=Role.MECHANIC,
            user__branch_memberships__branch=branch,
            user__branch_memberships__position=BranchStaff.Position.MECHANIC,
            user__branch_memberships__is_active=True,
        ).distinct().select_related("user")

        data = [
            {
                "id": mechanic.id,
                "user_id": mechanic.user_id,
                "name": mechanic.user.username,
                "experience_years": mechanic.experience_years,
                "bio": mechanic.bio,
            }
            for mechanic in mechanics
        ]

        return Response(data)


class RequestMechanicView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != Role.CUSTOMER:
            return Response(
                {"detail": "Only customers can request a mechanic."},
                status=status.HTTP_403_FORBIDDEN,
            )

        branch_id = request.data.get("branch")

        if not branch_id:
            raise ValidationError({"branch": "Branch ID is required."})

        branch = get_object_or_404(
            WorkshopBranch,
            pk=branch_id,
            is_active=True,
            workshop__is_active=True,
        )

        with transaction.atomic():
            assistance_request = get_object_or_404(
                AssistanceRequest.objects.select_for_update(),
                pk=pk,
                customer__user=request.user,
            )

            if assistance_request.status != AssistanceRequest.Status.PENDING:
                raise ValidationError("This request is no longer pending.")

            assistance_request.branch = branch
            assistance_request.status = AssistanceRequest.Status.REQUESTED
            assistance_request.save(
                update_fields=["branch", "status", "updated_at"]
            )

            create_notification(
                recipient=branch.workshop.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="New roadside assistance request",
                message=(
                    f"{request.user.username} requested roadside assistance "
                    f"at {branch.workshop.name} - {branch.name}."
                ),
                related_url="/assistance/requests/",
                send_push=True,
                send_email=False,
            )

            if branch.manager_id and branch.manager_id != branch.workshop.owner_id:
                create_notification(
                    recipient=branch.manager,
                    notification_type=Notification.NotificationType.WORKSHOP,
                    title="New roadside assistance request",
                    message=(
                        f"{request.user.username} requested roadside assistance "
                        f"at {branch.workshop.name} - {branch.name}."
                    ),
                    related_url="/assistance/requests/",
                )

            available_mechanics = MechanicProfile.objects.filter(
                is_available=True,
                user__role=Role.MECHANIC,
                user__is_active=True,
                user__branch_memberships__branch=branch,
                user__branch_memberships__position=BranchStaff.Position.MECHANIC,
                user__branch_memberships__is_active=True,
            ).exclude(
                user_id=branch.workshop.owner_id
            ).distinct().select_related("user")

            for mechanic_profile in available_mechanics:
                create_notification(
                    recipient=mechanic_profile.user,
                    notification_type=Notification.NotificationType.MECHANIC_ASSIGNMENT,
                    title="Roadside assistance needed",
                    message=(
                        f"{request.user.username} requested roadside assistance "
                        f"at {branch.workshop.name} - {branch.name}."
                    ),
                    related_url="/assistance/requests/",
                )

        return Response(AssistanceRequestSerializer(assistance_request).data)


class AcceptAssistanceRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != Role.MECHANIC:
            return Response(
                {"detail": "Only mechanics can accept help requests."},
                status=status.HTTP_403_FORBIDDEN,
            )

        mechanic = get_object_or_404(
            MechanicProfile,
            user=request.user,
            is_available=True,
        )

        with transaction.atomic():
            assistance_request = get_object_or_404(
                AssistanceRequest.objects.select_for_update(),
                pk=pk,
                status=AssistanceRequest.Status.REQUESTED,
                mechanic__isnull=True,
            )

            membership_exists = BranchStaff.objects.filter(
                user=request.user,
                branch=assistance_request.branch,
                position=BranchStaff.Position.MECHANIC,
                is_active=True,
            ).exists()

            if not membership_exists:
                return Response(
                    {"detail": "You are not assigned to this branch."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            assistance_request.mechanic = mechanic
            assistance_request.status = AssistanceRequest.Status.ACCEPTED
            assistance_request.accepted_at = timezone.now()
            assistance_request.save(
                update_fields=[
                    "mechanic",
                    "status",
                    "accepted_at",
                    "updated_at",
                ]
            )

            create_notification(
                recipient=assistance_request.customer.user,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Mechanic accepted your assistance request",
                message=(
                    f"{request.user.username} accepted your roadside "
                    f"assistance request."
                ),
                related_url="/assistance/requests/",
                send_push=True,
                send_email=False,
            )

            create_notification(
                recipient=assistance_request.branch.workshop.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Roadside assistance request accepted",
                message=(
                    f"{request.user.username} accepted assistance request "
                    f"#{assistance_request.id} at "
                    f"{assistance_request.branch.name}."
                ),
                related_url="/assistance/requests/",
                send_push=True,
                send_email=False,
            )

            if (
                assistance_request.branch.manager_id
                and assistance_request.branch.manager_id
                != assistance_request.branch.workshop.owner_id
            ):
                create_notification(
                    recipient=assistance_request.branch.manager,
                    notification_type=Notification.NotificationType.WORKSHOP,
                    title="Roadside assistance request accepted",
                    message=(
                        f"{request.user.username} accepted assistance request "
                        f"#{assistance_request.id} at "
                        f"{assistance_request.branch.name}."
                    ),
                    related_url="/assistance/requests/",
                )

        return Response(AssistanceRequestSerializer(assistance_request).data)


class ResolveAssistanceRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        with transaction.atomic():
            assistance_request = get_object_or_404(
                AssistanceRequest.objects.select_for_update(),
                pk=pk,
                mechanic__user=request.user,
                status__in=[
                    AssistanceRequest.Status.ACCEPTED,
                    AssistanceRequest.Status.IN_PROGRESS,
                ],
            )

            assistance_request.status = AssistanceRequest.Status.RESOLVED
            assistance_request.resolved_at = timezone.now()
            assistance_request.save(
                update_fields=["status", "resolved_at", "updated_at"]
            )

            branch = assistance_request.branch

            create_notification(
                recipient=assistance_request.customer.user,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Roadside assistance completed",
                message=(
                    f"Your roadside assistance request "
                    f"#{assistance_request.id} has been resolved."
                ),
                related_url="/assistance/requests/",
                send_push=True,
                send_email=False,
            )

            create_notification(
                recipient=branch.workshop.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Roadside assistance request resolved",
                message=(
                    f"{request.user.username} resolved assistance request "
                    f"#{assistance_request.id} at {branch.name}."
                ),
                related_url="/assistance/requests/",
                send_push=True,
                send_email=False,
            )

            if branch.manager_id and branch.manager_id != branch.workshop.owner_id:
                create_notification(
                    recipient=branch.manager,
                    notification_type=Notification.NotificationType.WORKSHOP,
                    title="Roadside assistance request resolved",
                    message=(
                        f"{request.user.username} resolved assistance request "
                        f"#{assistance_request.id} at {branch.name}."
                    ),
                    related_url="/assistance/requests/",
                )

        return Response(AssistanceRequestSerializer(assistance_request).data)
