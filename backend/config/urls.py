from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/customers/", include("customers.urls")),
    path("api/workshops/", include("workshops.urls")),
    path("api/staff/", include("staff.urls")),
    path("api/appointments/", include("appointments.urls")),
    path("api/repairs/", include("repairs.urls")),
    path("api/chat/", include("chat.urls")),
    path("api/assistance/", include("assistance.urls")),
    path("api/billing/", include("billing.urls")),
    path("api/notifications/", include("notifications.urls")),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
