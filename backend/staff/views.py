
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import (
    IsAdmin,
    IsMechanic,
    IsWorkshopOwner,
    IsWorkshopOwnerOrBranchManager,
)
from customers.models import CustomerProfile
from notifications.email import (
    schedule_email_task,
    send_mechanic_invitation_email,
)
from notifications.models import Notification
from notifications.services import create_notification
from workshops.access import managed_branches_for_user
from workshops.models import WorkshopBranch, WorkshopDepartment

from .models import (
    BranchStaff,
    MechanicInvitation,
    MechanicProfile,
    MechanicSkill,
    StaffWorkingHours,
)
from .serializers import (
    BranchStaffSerializer,
    MechanicInvitationAcceptSerializer,
    MechanicInvitationCreateSerializer,
    MechanicInvitationExistingUserAcceptSerializer,
    MechanicInvitationSerializer,
    MechanicProfileSerializer,
    MechanicSkillSerializer,
    StaffWorkingHoursSerializer,
)


User = get_user_model()


def owner_branches(user):
    return managed_branches_for_user(user)


def expire_invitation_if_needed(invitation):
    if (
        invitation.status == MechanicInvitation.Status.PENDING
        and invitation.expires_at <= timezone.now()
    ):
        invitation.status = MechanicInvitation.Status.EXPIRED
        invitation.save(update_fields=["status"])
        return True

    return False


class BranchStaffListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role in (
            User.Role.WORKSHOP_OWNER,
            User.Role.BRANCH_MANAGER,
        ):
            branch_id = request.query_params.get("branch")

            queryset = BranchStaff.objects.filter(
                branch__in=owner_branches(request.user)
            )

            if branch_id:
                if not str(branch_id).isdigit():
                    return Response(
                        {"branch": "Branch ID must be a valid integer."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                queryset = queryset.filter(branch_id=int(branch_id))

        elif request.user.role == User.Role.MECHANIC:
            queryset = BranchStaff.objects.filter(
                user=request.user,
                is_active=True,
                branch__is_active=True,
                branch__workshop__is_active=True,
            )

        elif request.user.role == User.Role.ADMIN:
            queryset = BranchStaff.objects.all()

        else:
            return Response(
                {"detail": "You do not have permission to view staff."},
                status=status.HTTP_403_FORBIDDEN,
            )

        queryset = queryset.select_related(
            "user",
            "branch",
            "branch__workshop",
        ).prefetch_related(
            "departments",
            "working_hours",
            "user__mechanic_profile__skills",
        ).order_by("branch__name", "user__username")

        return Response(BranchStaffSerializer(queryset, many=True).data)


class BranchStaffDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_staff(self, request, staff_id):
        if request.user.role in (
            User.Role.WORKSHOP_OWNER,
            User.Role.BRANCH_MANAGER,
        ):
            return BranchStaff.objects.filter(
                id=staff_id,
                branch__in=owner_branches(request.user),
            ).first()

        if request.user.role == User.Role.MECHANIC:
            return BranchStaff.objects.filter(
                id=staff_id,
                user=request.user,
                is_active=True,
            ).first()

        if request.user.role == User.Role.ADMIN:
            return BranchStaff.objects.filter(id=staff_id).first()

        return None

    def get(self, request, staff_id):
        staff_member = self.get_staff(request, staff_id)

        if staff_member is None:
            return Response(
                {"detail": "Staff member not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(BranchStaffSerializer(staff_member).data)

    def patch(self, request, staff_id):
        if request.user.role not in [
            User.Role.WORKSHOP_OWNER,
            User.Role.BRANCH_MANAGER,
            User.Role.ADMIN,
        ]:
            return Response(
                {"detail": "You cannot update staff details."},
                status=status.HTTP_403_FORBIDDEN,
            )

        staff_member = self.get_staff(request, staff_id)

        if staff_member is None:
            return Response(
                {"detail": "Staff member not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if request.user.role == User.Role.BRANCH_MANAGER and (
            staff_member.user_id == request.user.id
            or staff_member.position == BranchStaff.Position.BRANCH_ADMIN
        ):
            return Response(
                {"detail": "Branch Managers cannot modify manager memberships."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if (
            not staff_member.branch.is_active
            or not staff_member.branch.workshop.is_active
        ):
            return Response(
                {"detail": "Staff branch is inactive."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = BranchStaffSerializer(
            staff_member,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data)


class BranchStaffDeactivateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, staff_id):
        if request.user.role not in [
            User.Role.WORKSHOP_OWNER,
            User.Role.BRANCH_MANAGER,
            User.Role.ADMIN,
        ]:
            return Response(
                {"detail": "You cannot deactivate staff."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if request.user.role in (
            User.Role.WORKSHOP_OWNER,
            User.Role.BRANCH_MANAGER,
        ):
            staff_member = BranchStaff.objects.filter(
                id=staff_id,
                branch__in=owner_branches(request.user),
            ).first()
        else:
            staff_member = BranchStaff.objects.filter(
                id=staff_id
            ).first()

        if staff_member is None:
            return Response(
                {"detail": "Staff member not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if request.user.role == User.Role.BRANCH_MANAGER and (
            staff_member.user_id == request.user.id
            or staff_member.position == BranchStaff.Position.BRANCH_ADMIN
        ):
            return Response(
                {"detail": "Branch Managers cannot deactivate manager memberships."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not staff_member.is_active:
            return Response(
                {"detail": "Staff member is already inactive."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        staff_member.is_active = False
        staff_member.save(update_fields=["is_active"])

        return Response({
            "message": "Staff membership deactivated.",
        })


class MechanicInvitationListCreateView(APIView):
    permission_classes = [IsWorkshopOwnerOrBranchManager]

    def get(self, request):
        queryset = MechanicInvitation.objects.filter(
            branch__in=owner_branches(request.user)
        ).select_related(
            "branch",
            "branch__workshop",
            "invited_by",
            "accepted_by",
        )

        branch_id = request.query_params.get("branch")

        if branch_id:
            if not str(branch_id).isdigit():
                return Response(
                    {"branch": "Branch ID must be a valid integer."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(branch_id=int(branch_id))

        status_filter = request.query_params.get("status")

        if status_filter:
            valid_statuses = [
                choice[0]
                for choice in MechanicInvitation.Status.choices
            ]

            if status_filter not in valid_statuses:
                return Response(
                    {"detail": "Invalid invitation status."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            queryset = queryset.filter(status=status_filter)

        for invitation in queryset:
            expire_invitation_if_needed(invitation)

        return Response(
            MechanicInvitationSerializer(queryset, many=True).data
        )

    @transaction.atomic
    def post(self, request):
        serializer = MechanicInvitationCreateSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        branch = owner_branches(request.user).select_related("workshop").get(
            id=serializer.validated_data["branch_id"],
        )
        email = serializer.validated_data["email"]

        existing_user = User.objects.filter(
            email__iexact=email
        ).first()

        if existing_user and existing_user.role != User.Role.MECHANIC:
            return Response(
                {
                    "detail": (
                        "This email belongs to an account that cannot "
                        "be invited as a mechanic."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if existing_user and not existing_user.is_active:
            return Response(
                {"detail": "This mechanic account is inactive."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        pending = MechanicInvitation.objects.filter(
            branch=branch,
            email__iexact=email,
            status=MechanicInvitation.Status.PENDING,
        ).first()

        if pending:
            if expire_invitation_if_needed(pending):
                pending = None
            else:
                return Response(
                    {
                        "detail": (
                            "A pending invitation already exists "
                            "for this email and branch."
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        if existing_user and BranchStaff.objects.filter(
            branch=branch,
            user=existing_user,
            is_active=True,
        ).exists():
            return Response(
                {"detail": "This mechanic is already active in this branch."},
                status=status.HTTP_409_CONFLICT,
            )

        invitation = MechanicInvitation.objects.create(
            branch=branch,
            email=email,
            invited_by=request.user,
        )

        if existing_user:
            create_notification(
                recipient=existing_user,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Mechanic invitation received",
                message=(
                    f"{branch.workshop.name} invited you to join "
                    f"{branch.name}."
                ),
                related_url="/staff/invitations/",
                send_email=False,
            )

        inv_email = invitation.email
        inv_workshop = branch.workshop.name
        inv_branch = branch.name
        inv_by = request.user.get_full_name() or request.user.username
        inv_token = str(invitation.token)
        inv_expires = invitation.expires_at
        transaction.on_commit(
            lambda: schedule_email_task(
                send_mechanic_invitation_email,
                recipient_email=inv_email,
                workshop_name=inv_workshop,
                branch_name=inv_branch,
                invited_by_name=inv_by,
                acceptance_token=inv_token,
                expires_at=inv_expires,
                task_name=f"mechanic_invite_email_{invitation.id}",
            )
        )

        return Response(
            {
                "message": "Mechanic invitation created.",
                "invitation": MechanicInvitationSerializer(invitation).data,
                "acceptance_token": str(invitation.token),
            },
            status=status.HTTP_201_CREATED,
        )


class MechanicInvitationRevokeView(APIView):
    permission_classes = [IsWorkshopOwnerOrBranchManager]

    @transaction.atomic
    def post(self, request, invitation_id):
        invitation = (
            MechanicInvitation.objects
            .select_for_update()
            .select_related("branch", "branch__workshop")
            .filter(
                id=invitation_id,
                branch__in=owner_branches(request.user),
            )
            .first()
        )

        if invitation is None:
            return Response(
                {"detail": "Invitation not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        expire_invitation_if_needed(invitation)

        if invitation.status != MechanicInvitation.Status.PENDING:
            return Response(
                {"detail": "Only pending invitations can be revoked."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        invitation.status = MechanicInvitation.Status.REVOKED
        invitation.save(update_fields=["status"])

        invited_mechanic = User.objects.filter(
            email__iexact=invitation.email,
            role=User.Role.MECHANIC,
        ).first()

        if invited_mechanic:
            create_notification(
                recipient=invited_mechanic,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Mechanic invitation revoked",
                message=(
                    f"Your invitation to join "
                    f"{invitation.branch.workshop.name} "
                    f"({invitation.branch.name}) was revoked."
                ),
                related_url="/staff/invitations/",
            )

        return Response({"message": "Invitation revoked."})


class MechanicInvitationAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.role not in [
            User.Role.CUSTOMER,
            User.Role.MECHANIC,
        ]:
            return Response(
                {"detail": "This account cannot accept mechanic invitations."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if (
            request.user.role == User.Role.CUSTOMER
            and not CustomerProfile.objects.filter(
                user=request.user
            ).exists()
        ):
            return Response(
                {"detail": "Customer profile not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = MechanicInvitationExistingUserAcceptSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        try:
            with transaction.atomic():
                invitation = (
                    MechanicInvitation.objects
                    .select_for_update()
                    .select_related("branch", "branch__workshop")
                    .filter(token=serializer.validated_data["token"])
                    .first()
                )

                if invitation is None:
                    return Response(
                        {"detail": "Invalid invitation token."},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                if expire_invitation_if_needed(invitation):
                    return Response(
                        {"detail": "This invitation has expired."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if invitation.status != MechanicInvitation.Status.PENDING:
                    return Response(
                        {"detail": "This invitation is no longer valid."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if (
                    not invitation.branch.is_active
                    or not invitation.branch.workshop.is_active
                ):
                    return Response(
                        {"detail": "This workshop branch is inactive."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                user = request.user

                if user.role == User.Role.CUSTOMER:
                    if user.email.lower() != invitation.email.lower():
                        return Response(
                            {"detail": "Invitation email does not match your account."},
                            status=status.HTTP_403_FORBIDDEN,
                        )

                    user.role = User.Role.MECHANIC
                    user.save(update_fields=["role"])

                    MechanicProfile.objects.get_or_create(user=user)

                elif user.email.lower() != invitation.email.lower():
                    return Response(
                        {"detail": "Invitation email does not match your account."},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                MechanicProfile.objects.get_or_create(user=user)

                if BranchStaff.objects.filter(
                    branch=invitation.branch,
                    user=user,
                ).exists():
                    return Response(
                        {"detail": "You already have a staff membership for this branch."},
                        status=status.HTTP_409_CONFLICT,
                    )

                BranchStaff.objects.create(
                    branch=invitation.branch,
                    user=user,
                    position=BranchStaff.Position.MECHANIC,
                )

                invitation.status = MechanicInvitation.Status.ACCEPTED
                invitation.accepted_by = user
                invitation.accepted_at = timezone.now()
                invitation.save(
                    update_fields=[
                        "status",
                        "accepted_by",
                        "accepted_at",
                    ]
                )

                create_notification(
                    recipient=invitation.branch.workshop.owner,
                    notification_type=Notification.NotificationType.WORKSHOP,
                    title="Mechanic joined your workshop",
                    message=(
                        f"{user.get_full_name().strip() or user.username} "
                        f"accepted the invitation and joined "
                        f"{invitation.branch.name}."
                    ),
                    related_url="/staff/",
                )

        except IntegrityError:
            return Response(
                {"detail": "The invitation could not be accepted. Please try again."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response({
            "message": "Mechanic invitation accepted.",
            "staff": BranchStaffSerializer(
                BranchStaff.objects.select_related(
                    "user",
                    "branch",
                ).get(
                    branch=invitation.branch,
                    user=request.user,
                )
            ).data,
        })


class MechanicInvitationNewAccountAcceptView(APIView):
    permission_classes = []

    def post(self, request):
        serializer = MechanicInvitationAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        try:
            with transaction.atomic():
                invitation = (
                    MechanicInvitation.objects
                    .select_for_update()
                    .select_related("branch", "branch__workshop")
                    .filter(token=data["token"])
                    .first()
                )

                if invitation is None:
                    return Response(
                        {"detail": "Invalid invitation token."},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                if expire_invitation_if_needed(invitation):
                    return Response(
                        {"detail": "This invitation has expired."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if invitation.status != MechanicInvitation.Status.PENDING:
                    return Response(
                        {"detail": "This invitation is no longer valid."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if (
                    not invitation.branch.is_active
                    or not invitation.branch.workshop.is_active
                ):
                    return Response(
                        {"detail": "This workshop branch is inactive."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if User.objects.filter(
                    email__iexact=invitation.email
                ).exists():
                    return Response(
                        {
                            "detail": (
                                "An account already exists for this email. "
                                "Log in and accept the invitation instead."
                            )
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

                user = User.objects.create_user(
                    username=data["username"],
                    email=invitation.email,
                    password=data["password"],
                    first_name=data.get("first_name", ""),
                    last_name=data.get("last_name", ""),
                    role=User.Role.MECHANIC,
                )

                MechanicProfile.objects.create(user=user)

                BranchStaff.objects.create(
                    branch=invitation.branch,
                    user=user,
                    position=BranchStaff.Position.MECHANIC,
                )

                invitation.status = MechanicInvitation.Status.ACCEPTED
                invitation.accepted_by = user
                invitation.accepted_at = timezone.now()
                invitation.save(
                    update_fields=[
                        "status",
                        "accepted_by",
                        "accepted_at",
                    ]
                )

                create_notification(
                    recipient=invitation.branch.workshop.owner,
                    notification_type=Notification.NotificationType.WORKSHOP,
                    title="New mechanic joined your workshop",
                    message=(
                        f"{user.get_full_name().strip() or user.username} "
                        f"registered and joined {invitation.branch.name}."
                    ),
                    related_url="/staff/",
                )

        except IntegrityError:
            return Response(
                {"detail": "Account creation failed. Please try again."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                "message": "Mechanic account created and invitation accepted.",
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "role": user.role,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class MechanicProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role == User.Role.MECHANIC:
            profile = MechanicProfile.objects.filter(
                user=request.user
            ).first()

        elif request.user.role in (
            User.Role.WORKSHOP_OWNER,
            User.Role.BRANCH_MANAGER,
        ):
            mechanic_id = request.query_params.get("mechanic")

            profile = MechanicProfile.objects.filter(
                user__branch_memberships__branch__in=owner_branches(request.user),
                user__branch_memberships__is_active=True,
            ).filter(
                Q(user_id=mechanic_id) if mechanic_id else Q()
            ).distinct().first()

        elif request.user.role == User.Role.ADMIN:
            mechanic_id = request.query_params.get("mechanic")

            profile = MechanicProfile.objects.filter(
                user_id=mechanic_id
            ).first() if mechanic_id else None

        else:
            return Response(
                {"detail": "You cannot view mechanic profiles."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if profile is None:
            return Response(
                {"detail": "Mechanic profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(MechanicProfileSerializer(profile).data)

    def patch(self, request):
        if request.user.role != User.Role.MECHANIC:
            return Response(
                {"detail": "Only mechanics can update their own profile."},
                status=status.HTTP_403_FORBIDDEN,
            )

        profile = MechanicProfile.objects.filter(
            user=request.user
        ).first()

        if profile is None:
            return Response(
                {"detail": "Mechanic profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = MechanicProfileSerializer(
            profile,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data)


class MechanicSkillListView(generics.ListAPIView):
    serializer_class = MechanicSkillSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return MechanicSkill.objects.filter(is_active=True)


class StaffWorkingHoursListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get_staff(self, request, staff_id):
        if request.user.role in (
            User.Role.WORKSHOP_OWNER,
            User.Role.BRANCH_MANAGER,
        ):
            return BranchStaff.objects.filter(
                id=staff_id,
                branch__in=owner_branches(request.user),
            ).first()

        if request.user.role == User.Role.MECHANIC:
            return BranchStaff.objects.filter(
                id=staff_id,
                user=request.user,
                is_active=True,
            ).first()

        if request.user.role == User.Role.ADMIN:
            return BranchStaff.objects.filter(id=staff_id).first()

        return None

    def get(self, request, staff_id):
        staff_member = self.get_staff(request, staff_id)

        if staff_member is None:
            return Response(
                {"detail": "Staff member not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        hours = staff_member.working_hours.all()

        return Response(
            StaffWorkingHoursSerializer(hours, many=True).data
        )

    def post(self, request, staff_id):
        if request.user.role not in [
            User.Role.WORKSHOP_OWNER,
            User.Role.BRANCH_MANAGER,
            User.Role.ADMIN,
        ]:
            return Response(
                {"detail": "You cannot manage working hours."},
                status=status.HTTP_403_FORBIDDEN,
            )

        staff_member = self.get_staff(request, staff_id)

        if staff_member is None:
            return Response(
                {"detail": "Staff member not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = StaffWorkingHoursSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if StaffWorkingHours.objects.filter(
            staff_member=staff_member,
            weekday=serializer.validated_data["weekday"],
        ).exists():
            return Response(
                {"detail": "Working hours already exist for this weekday."},
                status=status.HTTP_409_CONFLICT,
            )

        hours = serializer.save(staff_member=staff_member)

        return Response(
            StaffWorkingHoursSerializer(hours).data,
            status=status.HTTP_201_CREATED,
        )


class StaffWorkingHoursDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request, staff_id, hours_id):
        if request.user.role in (
            User.Role.WORKSHOP_OWNER,
            User.Role.BRANCH_MANAGER,
        ):
            return StaffWorkingHours.objects.filter(
                id=hours_id,
                staff_member_id=staff_id,
                staff_member__branch__in=owner_branches(request.user),
            ).first()

        if request.user.role == User.Role.ADMIN:
            return StaffWorkingHours.objects.filter(
                id=hours_id,
                staff_member_id=staff_id,
            ).first()

        return None

    def patch(self, request, staff_id, hours_id):
        if request.user.role not in [
            User.Role.WORKSHOP_OWNER,
            User.Role.BRANCH_MANAGER,
            User.Role.ADMIN,
        ]:
            return Response(
                {"detail": "You cannot update working hours."},
                status=status.HTTP_403_FORBIDDEN,
            )

        hours = self.get_object(request, staff_id, hours_id)

        if hours is None:
            return Response(
                {"detail": "Working hours not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = StaffWorkingHoursSerializer(
            hours,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data)

    def delete(self, request, staff_id, hours_id):
        if request.user.role not in [
            User.Role.WORKSHOP_OWNER,
            User.Role.BRANCH_MANAGER,
            User.Role.ADMIN,
        ]:
            return Response(
                {"detail": "You cannot delete working hours."},
                status=status.HTTP_403_FORBIDDEN,
            )

        hours = self.get_object(request, staff_id, hours_id)

        if hours is None:
            return Response(
                {"detail": "Working hours not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        hours.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)
