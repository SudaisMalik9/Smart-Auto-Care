from django.conf import settings
from django.contrib import admin
from django.http import Http404, HttpResponseForbidden
from django.urls import include, path, re_path
from django.views.static import serve as static_serve


def _serve_public_media(request, path, document_root=None):
    """
    Strictly block direct access to private uploaded documents under `private/`
    in all modes (must be downloaded via IsAdmin document endpoints), and serve
    non-private MEDIA files only when DEBUG=True.
    """
    normalized = (path or "").lstrip("/").replace("\\", "/")
    if normalized == "private" or normalized.startswith("private/"):
        return HttpResponseForbidden(
            "Direct access to private documents is forbidden."
        )
    if not settings.DEBUG:
        raise Http404("Media serving is disabled when DEBUG is False.")
    return static_serve(request, path, document_root=document_root)


media_prefix = settings.MEDIA_URL.lstrip("/")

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
    re_path(
        rf"^{media_prefix}(?P<path>.*)$",
        _serve_public_media,
        {"document_root": settings.MEDIA_ROOT},
    ),
]
