
from django.urls import path

from .views import (
    BranchStaffDeactivateView,
    BranchStaffDetailView,
    BranchStaffListCreateView,
    MechanicInvitationAcceptView,
    MechanicInvitationListCreateView,
    MechanicInvitationNewAccountAcceptView,
    MechanicInvitationRevokeView,
    MechanicProfileView,
    MechanicSkillListView,
    StaffWorkingHoursDetailView,
    StaffWorkingHoursListCreateView,
)


urlpatterns = [
    # Branch staff
    path(
        "",
        BranchStaffListCreateView.as_view(),
        name="staff-list",
    ),
    path(
        "<int:staff_id>/",
        BranchStaffDetailView.as_view(),
        name="staff-detail",
    ),
    path(
        "<int:staff_id>/deactivate/",
        BranchStaffDeactivateView.as_view(),
        name="staff-deactivate",
    ),

    # Mechanic invitations
    path(
        "invitations/",
        MechanicInvitationListCreateView.as_view(),
        name="mechanic-invitation-list-create",
    ),
    path(
        "invitations/accept/",
        MechanicInvitationAcceptView.as_view(),
        name="mechanic-invitation-accept",
    ),
    path(
        "invitations/register/",
        MechanicInvitationNewAccountAcceptView.as_view(),
        name="mechanic-invitation-register",
    ),
    path(
        "invitations/<int:invitation_id>/revoke/",
        MechanicInvitationRevokeView.as_view(),
        name="mechanic-invitation-revoke",
    ),

    # Mechanic profiles and skills
    path(
        "mechanic-profile/",
        MechanicProfileView.as_view(),
        name="mechanic-profile",
    ),
    path(
        "skills/",
        MechanicSkillListView.as_view(),
        name="mechanic-skills",
    ),

    # Staff working hours
    path(
        "<int:staff_id>/working-hours/",
        StaffWorkingHoursListCreateView.as_view(),
        name="staff-working-hours",
    ),
    path(
        "<int:staff_id>/working-hours/<int:hours_id>/",
        StaffWorkingHoursDetailView.as_view(),
        name="staff-working-hours-detail",
    ),
]
