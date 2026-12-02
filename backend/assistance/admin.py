from django.contrib import admin

from .models import AssistanceCategory, AssistanceRequest


@admin.register(AssistanceCategory)
class AssistanceCategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(AssistanceRequest)
class AssistanceRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "customer",
        "vehicle",
        "category",
        "status",
        "branch",
        "mechanic",
        "created_at",
    )
    list_filter = ("status", "category")
    search_fields = ("description",)