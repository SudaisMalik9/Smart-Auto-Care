
from django.contrib import admin
from django.urls import path
from website import views


urlpatterns = [
    path("", views.root_redirect, name="root_redirect"),
    path("login/", views.unified_login, name="unified_login"),
    path("django-admin/", admin.site.urls),

    # Admin
    path("admin-login/", views.admin_login, name="admin_login"),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("admin-api/live-status/", views.admin_live_status, name="admin_live_status"),
    path(
        "admin-workshop-moderation/<int:workshop_id>/history/",
        views.admin_workshop_moderation_history,
        name="admin_workshop_moderation_history",
    ),
    path(
        "admin-workshop-moderation/<int:workshop_id>/<str:action>/",
        views.admin_workshop_moderation_action,
        name="admin_workshop_moderation_action",
    ),
    path(
        "admin-reapproval-requests/<int:request_id>/review/",
        views.admin_reapproval_request_review,
        name="admin_reapproval_request_review",
    ),
    path(
        "admin-branch-manager-requests/<int:request_id>/review/",
        views.admin_branch_manager_request_review,
        name="admin_branch_manager_request_review",
    ),

    path("admin-logout/", views.admin_logout, name="admin_logout"),
    path(
        "admin-workshop-applications/<int:application_id>/review/",
        views.admin_workshop_application_review,
        name="admin_workshop_application_review",
    ),
    path(
        "admin-workshop-applications/<int:application_id>/document/",
        views.admin_workshop_application_document,
        name="admin_workshop_application_document",
    ),
    path(
        "admin-branch-applications/<int:application_id>/review/",
        views.admin_branch_application_review,
        name="admin_branch_application_review",
    ),
    path(
        "admin-branch-applications/<int:application_id>/document/",
        views.admin_branch_application_document,
        name="admin_branch_application_document",
    ),
    path(
        "admin-notifications/<int:notification_id>/read/",
        views.admin_notification_mark_read,
        name="admin_notification_mark_read",
    ),
    path(
        "admin-notifications/read-all/",
        views.admin_notifications_mark_all_read,
        name="admin_notifications_mark_all_read",
    ),
    path(
        "admin-notifications/<int:notification_id>/delete/",
        views.admin_notification_delete,
        name="admin_notification_delete",
    ),

    # Workshop Owner Dashboard
    path(
        "workshop-dashboard/",
        views.workshop_dashboard,
        name="workshop_dashboard",
    ),
    path(
        "workshop-api/live-status/",
        views.workshop_live_status,
        name="workshop_live_status",
    ),
    path(
        "workshop-api/application-live-status/",
        views.workshop_application_live_status,
        name="workshop_application_live_status",
    ),
    path(
        "workshop-reapproval/request/",
        views.workshop_reapproval_request_create,
        name="workshop_reapproval_request_create",
    ),
    path(
        "workshop-create/",
        views.workshop_create,
        name="workshop_create",
    ),

    # Workshop Profile
    path(
        "workshop-profile/<int:workshop_id>/edit/",
        views.workshop_profile_edit,
        name="workshop_profile_edit",
    ),

    # Workshop Branches
    path(
        "workshop-branches/<int:workshop_id>/register/",
        views.workshop_branch_register,
        name="workshop_branch_register",
    ),
    path(
        "workshop-branches/<int:branch_id>/assign-manager/",
        views.workshop_branch_assign_manager,
        name="workshop_branch_assign_manager",
    ),
    path(
        "workshop-branches/<int:branch_id>/manager-invitations/create/",
        views.workshop_branch_manager_invite,
        name="workshop_branch_manager_invite",
    ),
    path(
        "workshop-branches/manager-invitations/<int:invitation_id>/revoke/",
        views.workshop_branch_manager_invitation_revoke,
        name="workshop_branch_manager_invitation_revoke",
    ),
    path(
        "workshop-branches/<int:workshop_id>/add/",
        views.workshop_branch_add,
        name="workshop_branch_add",
    ),
    path(
        "workshop-branches/<int:branch_id>/edit/",
        views.workshop_branch_edit,
        name="workshop_branch_edit",
    ),
    path(
        "workshop-branches/<int:branch_id>/deactivate/",
        views.workshop_branch_deactivate,
        name="workshop_branch_deactivate",
    ),

    # Workshop Services
    path(
        "workshop-services/<int:branch_id>/add/",
        views.workshop_service_add,
        name="workshop_service_add",
    ),
    path(
        "workshop-services/<int:service_id>/edit/",
        views.workshop_service_edit,
        name="workshop_service_edit",
    ),
    path(
        "workshop-services/<int:service_id>/deactivate/",
        views.workshop_service_deactivate,
        name="workshop_service_deactivate",
    ),

    # Workshop Bookings
    path(
        "workshop-bookings/<int:appointment_id>/confirm/",
        views.workshop_booking_confirm,
        name="workshop_booking_confirm",
    ),
    path(
        "workshop-bookings/<int:appointment_id>/reject/",
        views.workshop_booking_reject,
        name="workshop_booking_reject",
    ),
    path(
        "workshop-bookings/<int:appointment_id>/cancel/",
        views.workshop_booking_cancel,
        name="workshop_booking_cancel",
    ),
    path(
        "workshop-bookings/<int:appointment_id>/alternative/",
        views.workshop_booking_alternative,
        name="workshop_booking_alternative",
    ),
    path(
        "workshop-bookings/<int:appointment_id>/assign-mechanic/",
        views.workshop_booking_assign_mechanic,
        name="workshop_booking_assign_mechanic",
    ),
    path(
        "workshop-bookings/<int:appointment_id>/start/",
        views.workshop_booking_start,
        name="workshop_booking_start",
    ),
    path(
        "workshop-bookings/<int:appointment_id>/complete/",
        views.workshop_booking_complete,
        name="workshop_booking_complete",
    ),

    # Workshop Owner Notifications
    path(
        "workshop-notifications/<int:notification_id>/read/",
        views.workshop_notification_mark_read,
        name="workshop_notification_mark_read",
    ),
    path(
        "workshop-notifications/read-all/",
        views.workshop_notifications_mark_all_read,
        name="workshop_notifications_mark_all_read",
    ),
    path(
        "workshop-notifications/<int:notification_id>/delete/",
        views.workshop_notification_delete,
        name="workshop_notification_delete",
    ),

    # Workshop Departments
    path(
        "workshop-departments/<int:branch_id>/add/",
        views.workshop_department_add,
        name="workshop_department_add",
    ),
    path(
        "workshop-departments/<int:department_id>/edit/",
        views.workshop_department_edit,
        name="workshop_department_edit",
    ),
    path(
        "workshop-departments/<int:department_id>/deactivate/",
        views.workshop_department_deactivate,
        name="workshop_department_deactivate",
    ),

    # Workshop Branch Operating Hours
    path(
        "workshop-hours/<int:branch_id>/add/",
        views.workshop_operating_hours_add,
        name="workshop_operating_hours_add",
    ),
    path(
        "workshop-hours/<int:hours_id>/edit/",
        views.workshop_operating_hours_edit,
        name="workshop_operating_hours_edit",
    ),
    path(
        "workshop-hours/<int:hours_id>/delete/",
        views.workshop_operating_hours_delete,
        name="workshop_operating_hours_delete",
    ),

    # Workshop Staff, Invitations & Working Hours
    path(
        "workshop-staff/invitations/<int:branch_id>/create/",
        views.workshop_staff_invite,
        name="workshop_staff_invite",
    ),
    path(
        "workshop-staff/invitations/<int:invitation_id>/revoke/",
        views.workshop_staff_invitation_revoke,
        name="workshop_staff_invitation_revoke",
    ),
    path(
        "workshop-staff/<int:staff_id>/edit/",
        views.workshop_staff_edit,
        name="workshop_staff_edit",
    ),
    path(
        "workshop-staff/<int:staff_id>/deactivate/",
        views.workshop_staff_deactivate,
        name="workshop_staff_deactivate",
    ),
    path(
        "workshop-staff/<int:staff_id>/working-hours/add/",
        views.workshop_staff_working_hours_add,
        name="workshop_staff_working_hours_add",
    ),
    path(
        "workshop-staff/<int:staff_id>/working-hours/<int:hours_id>/edit/",
        views.workshop_staff_working_hours_edit,
        name="workshop_staff_working_hours_edit",
    ),
    path(
        "workshop-staff/<int:staff_id>/working-hours/<int:hours_id>/delete/",
        views.workshop_staff_working_hours_delete,
        name="workshop_staff_working_hours_delete",
    ),

    # Workshop Repair Jobs, Inspections & Tasks
    path(
        "workshop-repairs/create/",
        views.workshop_repair_create,
        name="workshop_repair_create",
    ),
    path(
        "workshop-repairs/<int:repair_id>/status/",
        views.workshop_repair_status_update,
        name="workshop_repair_status_update",
    ),
    path(
        "workshop-repairs/<int:repair_id>/inspections/add/",
        views.workshop_repair_inspection_add,
        name="workshop_repair_inspection_add",
    ),
    path(
        "workshop-repairs/<int:repair_id>/tasks/add/",
        views.workshop_repair_task_add,
        name="workshop_repair_task_add",
    ),
    path(
        "workshop-repairs/<int:repair_id>/tasks/<int:task_id>/update/",
        views.workshop_repair_task_update,
        name="workshop_repair_task_update",
    ),

    # Workshop Billing, Invoices & Payments
    path(
        "workshop-billing/invoices/create/",
        views.workshop_invoice_create,
        name="workshop_invoice_create",
    ),
    path(
        "workshop-billing/invoices/<int:invoice_id>/bill-image/",
        views.workshop_invoice_bill_image_upload,
        name="workshop_invoice_bill_image_upload",
    ),
    path(
        "workshop-billing/invoices/<int:invoice_id>/bill-image/view/",
        views.workshop_invoice_bill_image_view,
        name="workshop_invoice_bill_image_view",
    ),
    path(
        "workshop-billing/invoices/<int:invoice_id>/payments/add/",
        views.workshop_invoice_payment_add,
        name="workshop_invoice_payment_add",
    ),

    # Workshop Customer Chat
    path(
        "workshop-chat/<int:conversation_id>/messages/",
        views.workshop_chat_messages,
        name="workshop_chat_messages",
    ),
    path(
        "workshop-chat/<int:conversation_id>/send/",
        views.workshop_chat_send_message,
        name="workshop_chat_send_message",
    ),

    # Workshop Owner Authentication
    path(
        "workshop-login/",
        views.workshop_owner_login,
        name="workshop_owner_login",
    ),
    path(
        "register-workshop/",
        views.workshop_owner_register,
        name="workshop_owner_register",
    ),
    path(
        "workshop-applications/",
        views.workshop_application_status,
        name="workshop_application_status",
    ),
    # QR Pairing
    path(
        "workshop-pairing/",
        views.qr_pairing,
        name="qr_pairing",
    ),
    path(
        "website-api/pairing/generate/",
        views.pairing_generate,
        name="pairing_generate",
    ),
    path(
        "website-api/pairing/exchange/",
        views.pairing_exchange,
        name="pairing_exchange",
    ),

    # Branch Manager Invitation, Dashboard & Logout (uses single unified login)
    path(
        "branch-manager-invite/",
        views.branch_manager_invite_accept,
        name="branch_manager_invite_landing",
    ),
    path(
        "branch-manager-invite/<str:token>/",
        views.branch_manager_invite_accept,
        name="branch_manager_invite_accept",
    ),
    path(
        "branch-manager-login/",
        views.branch_manager_login,
        name="branch_manager_login",
    ),
    path(
        "branch-manager-dashboard/",
        views.branch_manager_dashboard,
        name="branch_manager_dashboard",
    ),
    path(
        "branch-manager-logout/",
        views.branch_manager_logout,
        name="branch_manager_logout",
    ),

    # Logout
    path(
        "workshop-logout/",
        views.website_logout,
        name="website_logout",
    ),
]
