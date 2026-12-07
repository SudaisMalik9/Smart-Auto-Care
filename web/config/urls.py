from django.contrib import admin
from django.urls import path
from website import views


urlpatterns = [
    path("django-admin/", admin.site.urls),

    # Admin
    path("admin-login/", views.admin_login, name="admin_login"),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("admin-logout/", views.admin_logout, name="admin_logout"),

    # Workshop Owner
    path(
        "workshop-dashboard/",
        views.workshop_dashboard,
        name="workshop_dashboard",
    ),
    path(
        "workshop-profile/<int:workshop_id>/edit/",
        views.workshop_profile_edit,
        name="workshop_profile_edit",
    ),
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
    path(
        "workshop-pairing/",
        views.qr_pairing,
        name="qr_pairing",
    ),

    # Temporary development login
    path(
        "workshop-dev-login/",
        views.workshop_dev_login,
        name="workshop_dev_login",
    ),

    # Original QR pairing API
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

    # Logout
    path(
        "workshop-logout/",
        views.website_logout,
        name="website_logout",
    ),
]