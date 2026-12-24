
from django.urls import path

from .views import (
    WorkshopOwnerApplicationListCreateView,
    AdminWorkshopApplicationListView,
    AdminWorkshopApplicationReviewView,
    AdminWorkshopApplicationDocumentView,
    WorkshopListCreateView,
    WorkshopDetailView,
    WorkshopBranchListCreateView,
    WorkshopBranchDetailView,
    BranchOperatingHoursListCreateView,
    BranchOperatingHoursDetailView,
    WorkshopDepartmentListCreateView,
    WorkshopDepartmentDetailView,
    WorkshopServiceListCreateView,
    WorkshopServiceDetailView,
    PublicWorkshopListView,
    PublicWorkshopDetailView,
    PublicBranchListView,
    PublicBranchServiceListView,
    PublicBranchAvailableSlotsView,
    AdminWorkshopModerationListView,
    AdminWorkshopSuspendView,
    AdminWorkshopReactivateView,
    AdminWorkshopModerationHistoryView,
    OwnerWorkshopSuspensionStatusView,
    OwnerWorkshopReapprovalListCreateView,
    AdminWorkshopReapprovalListView,
    AdminWorkshopReapprovalReviewView,
    BranchManagerAssignedBranchView,
    BranchManagerInvitationListCreateView,
    BranchManagerInvitationRevokeView,
    BranchManagerInvitationVerifyView,
    BranchManagerInvitationAcceptView,
    BranchManagerInvitationRegisterView,
    AdminBranchManagerInvitationListView,
    AdminBranchManagerInvitationReviewView,
)

urlpatterns = [
    # Workshop Owner applications
    path(
        "applications/",
        WorkshopOwnerApplicationListCreateView.as_view(),
        name="workshop-application-list-create",
    ),
    path(
        "admin/applications/",
        AdminWorkshopApplicationListView.as_view(),
        name="admin-workshop-application-list",
    ),
    path(
        "admin/applications/<int:pk>/review/",
        AdminWorkshopApplicationReviewView.as_view(),
        name="admin-workshop-application-review",
    ),
    path(
        "admin/applications/<int:pk>/document/",
        AdminWorkshopApplicationDocumentView.as_view(),
        name="admin-workshop-application-document",
    ),

    # Admin workshop moderation & owner suspension status
    path(
        "admin/moderation/workshops/",
        AdminWorkshopModerationListView.as_view(),
        name="admin-workshop-moderation-list",
    ),
    path(
        "admin/moderation/workshops/<int:workshop_id>/suspend/",
        AdminWorkshopSuspendView.as_view(),
        name="admin-workshop-suspend",
    ),
    path(
        "admin/moderation/workshops/<int:workshop_id>/reactivate/",
        AdminWorkshopReactivateView.as_view(),
        name="admin-workshop-reactivate",
    ),
    path(
        "admin/moderation/workshops/<int:workshop_id>/history/",
        AdminWorkshopModerationHistoryView.as_view(),
        name="admin-workshop-moderation-history",
    ),
    path(
        "owner/suspension-status/",
        OwnerWorkshopSuspensionStatusView.as_view(),
        name="owner-workshop-suspension-status",
    ),
    path(
        "owner/reapproval-requests/",
        OwnerWorkshopReapprovalListCreateView.as_view(),
        name="owner-workshop-reapproval-list-create",
    ),
    path(
        "admin/moderation/reapproval-requests/",
        AdminWorkshopReapprovalListView.as_view(),
        name="admin-workshop-reapproval-list",
    ),
    path(
        "admin/moderation/reapproval-requests/<int:pk>/review/",
        AdminWorkshopReapprovalReviewView.as_view(),
        name="admin-workshop-reapproval-review",
    ),

    # Branch Manager portal & invitation workflow
    path(
        "manager/branch/",
        BranchManagerAssignedBranchView.as_view(),
        name="branch-manager-assigned-branch",
    ),
    path(
        "branches/<int:branch_id>/manager-invitations/",
        BranchManagerInvitationListCreateView.as_view(),
        name="branch-manager-invitation-list-create",
    ),
    path(
        "manager-invitations/<int:invitation_id>/revoke/",
        BranchManagerInvitationRevokeView.as_view(),
        name="branch-manager-invitation-revoke",
    ),
    path(
        "manager-invitations/verify/",
        BranchManagerInvitationVerifyView.as_view(),
        name="branch-manager-invitation-verify",
    ),
    path(
        "manager-invitations/accept/",
        BranchManagerInvitationAcceptView.as_view(),
        name="branch-manager-invitation-accept",
    ),
    path(
        "manager-invitations/register/",
        BranchManagerInvitationRegisterView.as_view(),
        name="branch-manager-invitation-register",
    ),
    path(
        "admin/manager-invitations/",
        AdminBranchManagerInvitationListView.as_view(),
        name="admin-branch-manager-invitation-list",
    ),
    path(
        "admin/manager-invitations/<int:pk>/review/",
        AdminBranchManagerInvitationReviewView.as_view(),
        name="admin-branch-manager-invitation-review",
    ),

    # Public / customer workshop discovery
    path(
        "public/",
        PublicWorkshopListView.as_view(),
        name="public-workshop-list",
    ),
    path(
        "public/<int:pk>/",
        PublicWorkshopDetailView.as_view(),
        name="public-workshop-detail",
    ),
    path(
        "public/branches/",
        PublicBranchListView.as_view(),
        name="public-branch-list",
    ),
    path(
        "public/branches/<int:branch_pk>/services/",
        PublicBranchServiceListView.as_view(),
        name="public-branch-service-list",
    ),
    path(
        "public/branches/<int:branch_pk>/available-slots/",
        PublicBranchAvailableSlotsView.as_view(),
        name="public-branch-available-slots",
    ),

    # Workshop
    path(
        "",
        WorkshopListCreateView.as_view(),
        name="workshop-list-create",
    ),
    path(
        "<int:pk>/",
        WorkshopDetailView.as_view(),
        name="workshop-detail",
    ),

    # Branches
    path(
        "<int:workshop_pk>/branches/",
        WorkshopBranchListCreateView.as_view(),
        name="workshop-branch-list-create",
    ),
    path(
        "branches/<int:pk>/",
        WorkshopBranchDetailView.as_view(),
        name="workshop-branch-detail",
    ),

    # Operating hours
    path(
        "branches/<int:branch_pk>/operating-hours/",
        BranchOperatingHoursListCreateView.as_view(),
        name="branch-operating-hours-list-create",
    ),
    path(
        "operating-hours/<int:pk>/",
        BranchOperatingHoursDetailView.as_view(),
        name="branch-operating-hours-detail",
    ),

    # Departments
    path(
        "branches/<int:branch_pk>/departments/",
        WorkshopDepartmentListCreateView.as_view(),
        name="workshop-department-list-create",
    ),
    path(
        "departments/<int:pk>/",
        WorkshopDepartmentDetailView.as_view(),
        name="workshop-department-detail",
    ),

    # Services
    path(
        "branches/<int:branch_pk>/services/",
        WorkshopServiceListCreateView.as_view(),
        name="workshop-service-list-create",
    ),
    path(
        "services/<int:pk>/",
        WorkshopServiceDetailView.as_view(),
        name="workshop-service-detail",
    ),
]
