
from django.contrib import admin

from .models import (
    Workshop,
    WorkshopModerationLog,
    WorkshopReapprovalRequest,
    WorkshopBranch,
    BranchOperatingHours,
    WorkshopDepartment,
    WorkshopService,
    WorkshopOwnerApplication,
    BranchManagerInvitation,
    BranchRegistrationApplication,
)


class BranchOperatingHoursInline(admin.TabularInline):
    model = BranchOperatingHours
    extra = 1


class WorkshopDepartmentInline(admin.TabularInline):
    model = WorkshopDepartment
    extra = 0


class WorkshopServiceInline(admin.TabularInline):
    model = WorkshopService
    extra = 0


@admin.register(Workshop)
class WorkshopAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "owner",
        "email",
        "phone",
        "is_active",
        "is_suspended",
        "created_at",
    )
    list_filter = ("is_active", "is_suspended", "created_at")
    search_fields = (
        "name",
        "owner__username",
        "owner__email",
        "email",
        "phone",
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(WorkshopBranch)
class WorkshopBranchAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "workshop",
        "manager",
        "city",
        "is_primary",
        "is_active",
    )
    list_filter = ("city", "is_primary", "is_active")
    search_fields = (
        "name",
        "workshop__name",
        "city",
        "address",
    )
    inlines = [
        BranchOperatingHoursInline,
        WorkshopDepartmentInline,
        WorkshopServiceInline,
    ]
    readonly_fields = ("created_at", "updated_at")


@admin.register(BranchOperatingHours)
class BranchOperatingHoursAdmin(admin.ModelAdmin):
    list_display = (
        "branch",
        "weekday",
        "is_closed",
        "opening_time",
        "closing_time",
    )
    list_filter = ("weekday", "is_closed")
    search_fields = ("branch__name", "branch__workshop__name")


@admin.register(WorkshopDepartment)
class WorkshopDepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "branch", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "branch__name", "branch__workshop__name")
    readonly_fields = ("created_at",)


@admin.register(WorkshopService)
class WorkshopServiceAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "branch",
        "department",
        "price",
        "estimated_duration_minutes",
        "is_active",
    )
    list_filter = ("is_active",)
    search_fields = (
        "name",
        "branch__name",
        "branch__workshop__name",
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(WorkshopOwnerApplication)
class WorkshopOwnerApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "business_name",
        "applicant",
        "city",
        "business_phone",
        "status",
        "created_at",
        "reviewed_by",
        "reviewed_at",
    )
    list_filter = ("status", "city", "created_at")
    search_fields = (
        "business_name",
        "applicant__username",
        "applicant__email",
        "business_email",
        "business_phone",
        "city",
    )
    readonly_fields = (
        "applicant",
        "business_name",
        "business_email",
        "business_phone",
        "business_address",
        "city",
        "description",
        "business_document_name",
        "created_at",
        "updated_at",
        "reviewed_by",
        "reviewed_at",
    )
    fields = (
        "applicant",
        "business_name",
        "business_email",
        "business_phone",
        "business_address",
        "city",
        "description",
        "business_document_name",
        "status",
        "admin_note",
        "reviewed_by",
        "reviewed_at",
        "created_at",
        "updated_at",
    )

    def get_queryset(self, request):
        queryset = super().get_queryset(request)

        # Show pending applications by default.
        # Admin can select another status using the Status filter.
        if not request.GET.get("status__exact"):
            queryset = queryset.filter(
                status=WorkshopOwnerApplication.Status.PENDING
            )

        return queryset

    @admin.display(description="Uploaded document")
    def business_document_name(self, obj):
        if obj.business_document:
            return obj.business_document.name.split("/")[-1]
        return "No document uploaded"

    def has_add_permission(self, request):
        # Applications must be submitted by customers, not created by admins.
        return False


@admin.register(WorkshopModerationLog)
class WorkshopModerationLogAdmin(admin.ModelAdmin):
    list_display = (
        "workshop",
        "action",
        "indefinite",
        "suspension_until",
        "performed_by",
        "created_at",
    )
    list_filter = ("action", "indefinite", "created_at")
    search_fields = ("workshop__name", "reason", "performed_by__username")
    readonly_fields = ("created_at",)


@admin.register(WorkshopReapprovalRequest)
class WorkshopReapprovalRequestAdmin(admin.ModelAdmin):
    list_display = (
        "workshop",
        "requested_by",
        "status",
        "reviewed_by",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = (
        "workshop__name",
        "requested_by__username",
        "message",
    )
    readonly_fields = ("created_at", "updated_at", "reviewed_at")


@admin.register(BranchManagerInvitation)
class BranchManagerInvitationAdmin(admin.ModelAdmin):
    list_display = (
        "email",
        "branch",
        "user",
        "status",
        "invited_by",
        "reviewed_by",
        "expires_at",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = (
        "email",
        "branch__name",
        "branch__workshop__name",
        "user__username",
        "invited_by__username",
    )
    readonly_fields = ("token", "accepted_at", "reviewed_at", "created_at", "updated_at")


@admin.register(BranchRegistrationApplication)
class BranchRegistrationApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "workshop",
        "city",
        "manager_mode",
        "status",
        "submitted_by",
        "reviewed_by",
        "created_at",
    )
    list_filter = ("status", "manager_mode", "city", "created_at")
    search_fields = (
        "name",
        "workshop__name",
        "city",
        "email",
        "manager_email",
        "manager_username",
    )
    readonly_fields = (
        "created_branch",
        "reviewed_by",
        "reviewed_at",
        "created_at",
        "updated_at",
    )
    exclude = ("manager_password_hash",)
