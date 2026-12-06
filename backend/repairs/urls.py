from django.urls import path

from .views import (
    RepairJobListCreateView,
    RepairJobDetailView,
    RepairJobStatusView,
    RepairInspectionListCreateView,
    RepairTaskListCreateView,
    RepairTaskDetailView,
    RepairApprovalRespondView,
)

urlpatterns = [
    path(
        "",
        RepairJobListCreateView.as_view(),
        name="repair-job-list-create",
    ),
    path(
        "<int:repair_id>/",
        RepairJobDetailView.as_view(),
        name="repair-job-detail",
    ),
    path(
        "<int:repair_id>/status/",
        RepairJobStatusView.as_view(),
        name="repair-job-status",
    ),
    path(
        "<int:repair_id>/inspections/",
        RepairInspectionListCreateView.as_view(),
        name="repair-inspection-list-create",
    ),
    path(
        "<int:repair_id>/tasks/",
        RepairTaskListCreateView.as_view(),
        name="repair-task-list-create",
    ),
    path(
        "<int:repair_id>/tasks/<int:task_id>/",
        RepairTaskDetailView.as_view(),
        name="repair-task-detail",
    ),
    path(
        "<int:repair_id>/approvals/<int:approval_id>/respond/",
        RepairApprovalRespondView.as_view(),
        name="repair-approval-respond",
    ),
]