
import base64
import hashlib
import json
import mimetypes
import re
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import qrcode

from django.conf import settings
from django.contrib import messages
from django.http import HttpResponse, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST


# ---------------------------------------------------------
# BACKEND API HELPERS
# ---------------------------------------------------------

def backend_post(endpoint, payload):
    base_url = getattr(
        settings,
        "BACKEND_API_URL",
        "http://127.0.0.1:8000/api/",
    )

    url = base_url.rstrip("/") + "/" + endpoint.lstrip("/")

    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=10) as response:
            raw_data = response.read()

            if not raw_data:
                data = {}
            else:
                try:
                    data = json.loads(raw_data.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    data = {}

            return response.status, data

    except HTTPError as error:
        try:
            data = json.loads(error.read().decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            data = {
                "detail": f"Backend returned HTTP {error.code}."
            }

        return error.code, data

    except (URLError, TimeoutError, OSError):
        return 503, {
            "detail": "Cannot connect to the backend server."
        }


def backend_get(endpoint, token):
    base_url = getattr(
        settings,
        "BACKEND_API_URL",
        "http://127.0.0.1:8000/api/",
    )

    url = base_url.rstrip("/") + "/" + endpoint.lstrip("/")

    request = Request(
        url,
        headers={
            "Authorization": f"Token {token}",
            "Accept": "application/json",
        },
        method="GET",
    )

    try:
        with urlopen(request, timeout=10) as response:
            raw_data = response.read()

            if not raw_data:
                data = {}
            else:
                try:
                    data = json.loads(raw_data.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    data = {}

            return response.status, data


    except HTTPError as error:
        try:
            raw_error = error.read().decode("utf-8")
            data = json.loads(raw_error)
        except (ValueError, UnicodeDecodeError):
            if error.code == 404:
                data = {
                    "detail": (
                        "Backend API endpoint not found (HTTP 404). "
                        "This endpoint is not available on the running backend."
                    )
                }
            else:
                data = {
                    "detail": f"Backend returned HTTP {error.code}."
                }

        return error.code, data


    except (URLError, TimeoutError, OSError):
        return 503, {
            "detail": "Cannot connect to the backend server."
        }


def backend_authenticated_request(
    endpoint,
    token,
    method,
    payload=None,
):
    base_url = getattr(
        settings,
        "BACKEND_API_URL",
        "http://127.0.0.1:8000/api/",
    )

    url = base_url.rstrip("/") + "/" + endpoint.lstrip("/")

    headers = {
        "Authorization": f"Token {token}",
        "Accept": "application/json",
    }

    request_data = None

    if payload is not None:
        file_fields = (
            {
                key: value
                for key, value in payload.items()
                if value is not None and hasattr(value, "read")
            }
            if isinstance(payload, dict)
            else {}
        )

        if file_fields:
            boundary = "----SmartAutoCareMultipartFormBoundary"
            chunks = []

            for key, value in payload.items():
                if key in file_fields:
                    continue

                chunks.extend([
                    f"--{boundary}\r\n".encode(),
                    f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode(),
                    str(value if value is not None else "").encode("utf-8"),
                    b"\r\n",
                ])

            for key, uploaded_file in file_fields.items():
                filename = str(getattr(uploaded_file, "name", "upload"))
                filename = filename.replace("\\", "/").split("/")[-1].replace('"', "")
                content_type = (
                    getattr(uploaded_file, "content_type", None)
                    or "application/octet-stream"
                )
                if hasattr(uploaded_file, "seek"):
                    try:
                        uploaded_file.seek(0)
                    except Exception:
                        pass
                file_content = uploaded_file.read()

                chunks.extend([
                    f"--{boundary}\r\n".encode(),
                    f'Content-Disposition: form-data; name="{key}"; filename="{filename}"\r\n'.encode(),
                    f"Content-Type: {content_type}\r\n\r\n".encode(),
                    file_content,
                    b"\r\n",
                ])

            chunks.append(f"--{boundary}--\r\n".encode())
            request_data = b"".join(chunks)
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        else:
            request_data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

    api_request = Request(
        url,
        data=request_data,
        headers=headers,
        method=method,
    )

    try:
        with urlopen(api_request, timeout=10) as response:
            raw_data = response.read()

            if not raw_data:
                data = {}
            else:
                try:
                    data = json.loads(raw_data.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    data = {}

            return response.status, data

    except HTTPError as error:
        try:
            raw_data = error.read()
            data = json.loads(raw_data.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            data = {"detail": "Backend request failed."}

        return error.code, data

    except (URLError, TimeoutError, OSError):
        return 503, {
            "detail": "Cannot connect to the backend server."
        }


def backend_error_message(data, fallback):
    if isinstance(data, dict):
        detail = data.get("detail")

        if isinstance(detail, str) and detail:
            return detail

        for value in data.values():
            if isinstance(value, str) and value:
                return value

            if isinstance(value, list) and value:
                if isinstance(value[0], str):
                    return value[0]

    return fallback


def make_qr_data_uri(code):
    image = qrcode.make(code)
    buffer = BytesIO()
    image.save(buffer, format="PNG")

    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def extract_api_items(data):
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        if isinstance(data.get("results"), list):
            return data["results"]

        if isinstance(data.get("data"), list):
            return data["data"]

    return []


def backend_get_binary(endpoint, token):
    base_url = getattr(
        settings,
        "BACKEND_API_URL",
        "http://127.0.0.1:8000/api/",
    )

    url = base_url.rstrip("/") + "/" + endpoint.lstrip("/")

    api_request = Request(
        url,
        headers={
            "Authorization": f"Token {token}",
        },
        method="GET",
    )

    try:
        with urlopen(api_request, timeout=15) as response:
            content = response.read()
            content_type = (
                response.headers.get("Content-Type")
                or "application/octet-stream"
            )
            content_disposition = response.headers.get(
                "Content-Disposition", ""
            )
            return (
                response.status,
                content,
                content_type,
                content_disposition,
                "",
            )
    except HTTPError as error:
        try:
            raw = error.read().decode("utf-8")
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            data = {}
        message = backend_error_message(
            data,
            f"Unable to fetch document (HTTP {error.code}).",
        )
        return error.code, b"", "", "", message
    except (URLError, TimeoutError, OSError):
        return 503, b"", "", "", "Cannot connect to the backend server."


WEEKDAY_CHOICES = [
    (0, "Monday"),
    (1, "Tuesday"),
    (2, "Wednesday"),
    (3, "Thursday"),
    (4, "Friday"),
    (5, "Saturday"),
    (6, "Sunday"),
]

STAFF_POSITION_CHOICES = [
    ("MECHANIC", "Mechanic"),
    ("RECEPTIONIST", "Receptionist"),
    ("SERVICE_ADVISOR", "Service Advisor"),
    ("BRANCH_ADMIN", "Branch Admin"),
]

REPAIR_STATUS_LABELS = {
    "VEHICLE_RECEIVED": "Vehicle Received",
    "INSPECTION": "Inspection",
    "AWAITING_CUSTOMER_APPROVAL": "Awaiting Customer Approval",
    "AWAITING_PARTS": "Awaiting Parts",
    "IN_PROGRESS": "In Progress",
    "QUALITY_CHECK": "Quality Check",
    "COMPLETED": "Completed",
    "CANCELLED": "Cancelled",
}

REPAIR_ALLOWED_TRANSITIONS = {
    "VEHICLE_RECEIVED": [
        "INSPECTION",
        "AWAITING_CUSTOMER_APPROVAL",
        "IN_PROGRESS",
        "CANCELLED",
    ],
    "INSPECTION": [
        "AWAITING_CUSTOMER_APPROVAL",
        "AWAITING_PARTS",
        "IN_PROGRESS",
        "CANCELLED",
    ],
    "AWAITING_CUSTOMER_APPROVAL": [
        "IN_PROGRESS",
        "AWAITING_PARTS",
        "CANCELLED",
    ],
    "AWAITING_PARTS": [
        "IN_PROGRESS",
        "CANCELLED",
    ],
    "IN_PROGRESS": [
        "AWAITING_PARTS",
        "QUALITY_CHECK",
        "CANCELLED",
    ],
    "QUALITY_CHECK": [
        "IN_PROGRESS",
        "COMPLETED",
    ],
    "COMPLETED": [],
    "CANCELLED": [],
}

REPAIR_TASK_STATUS_CHOICES = [
    ("PENDING", "Pending"),
    ("IN_PROGRESS", "In Progress"),
    ("COMPLETED", "Completed"),
    ("BLOCKED", "Blocked"),
]

INVOICE_ITEM_TYPE_CHOICES = [
    ("LABOR", "Labor"),
    ("PART", "Spare Part"),
    ("OTHER", "Other"),
]

ADMIN_SESSION_KEYS = (
    "admin_authenticated",
    "admin_access_token",
    "admin_user",
    "admin_login_error",
)

WEBSITE_SESSION_KEYS = (
    "website_authenticated",
    "website_access_token",
    "website_user",
    "website_pairing_code",
)

ALLOWED_BUSINESS_DOC_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".webp"}
MAX_BUSINESS_DOC_BYTES = 5 * 1024 * 1024  # 5 MB


def _clear_admin_session(request):
    for key in ADMIN_SESSION_KEYS:
        request.session.pop(key, None)
    if not list(request.session.keys()):
        request.session.flush()


def _clear_website_session(request):
    for key in WEBSITE_SESSION_KEYS:
        request.session.pop(key, None)
    if not list(request.session.keys()):
        request.session.flush()


def _application_documents_dir():
    configured = getattr(settings, "APPLICATION_DOCUMENTS_DIR", None)
    if configured:
        return Path(configured)
    return Path(settings.BASE_DIR) / "media" / "application_documents"


def _validate_business_document(uploaded_file):
    if not uploaded_file:
        return False, "Please upload your workshop business document."

    filename = str(getattr(uploaded_file, "name", "") or "").strip()
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_BUSINESS_DOC_EXTENSIONS:
        return (
            False,
            "Business document must be a JPG, JPEG, PNG, WEBP, or PDF file.",
        )

    size = getattr(uploaded_file, "size", None)
    if size is not None:
        if size <= 0:
            return False, "Uploaded business document file is empty."
        if size > MAX_BUSINESS_DOC_BYTES:
            return False, "Business document must not exceed 5 MB."

    return True, ""


def _read_uploaded_file_bytes(uploaded_file):
    if not uploaded_file:
        return b""
    try:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
        raw = uploaded_file.read()
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
        return raw if isinstance(raw, (bytes, bytearray)) else b""
    except Exception:
        return b""


def _save_local_application_document(application_id, uploaded_file, raw_bytes=None):
    try:
        app_id = int(application_id)
    except (TypeError, ValueError):
        return False

    if raw_bytes is None:
        raw_bytes = _read_uploaded_file_bytes(uploaded_file)
    if not raw_bytes:
        return False

    orig_name = str(getattr(uploaded_file, "name", "") or f"document_{app_id}")
    orig_name = orig_name.replace("\\", "/").split("/")[-1]
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(orig_name).stem).strip("._") or "document"
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_BUSINESS_DOC_EXTENSIONS:
        ext = ".bin"
    stored_filename = f"app_{app_id}_{safe_stem[:60]}{ext}"

    content_type = (
        getattr(uploaded_file, "content_type", None)
        or mimetypes.guess_type(orig_name)[0]
        or "application/octet-stream"
    )

    try:
        doc_dir = _application_documents_dir()
        doc_dir.mkdir(parents=True, exist_ok=True)
        for existing in doc_dir.glob(f"app_{app_id}_*"):
            try:
                existing.unlink()
            except OSError:
                pass
        file_path = doc_dir / stored_filename
        file_path.write_bytes(bytes(raw_bytes))
        meta_path = doc_dir / f"app_{app_id}.meta.json"
        meta_path.write_text(
            json.dumps(
                {
                    "stored_filename": stored_filename,
                    "original_filename": orig_name,
                    "content_type": content_type,
                }
            ),
            encoding="utf-8",
        )
        return True
    except OSError:
        return False


def _get_local_application_document(application_id):
    try:
        app_id = int(application_id)
    except (TypeError, ValueError):
        return None

    doc_dir = _application_documents_dir()
    meta_path = doc_dir / f"app_{app_id}.meta.json"
    if not meta_path.is_file():
        return None

    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        stored_name = str(meta.get("stored_filename", "")).strip()
        if not stored_name or "/" in stored_name or "\\" in stored_name:
            return None
        file_path = (doc_dir / stored_name).resolve()
        if doc_dir.resolve() not in file_path.parents or not file_path.is_file():
            return None
        content = file_path.read_bytes()
        content_type = (
            str(meta.get("content_type") or "").strip()
            or mimetypes.guess_type(stored_name)[0]
            or "application/octet-stream"
        )
        original_filename = str(meta.get("original_filename") or stored_name).strip()
        return content, content_type, original_filename
    except (OSError, ValueError, TypeError):
        return None


def _has_local_application_document(application_id):
    try:
        app_id = int(application_id)
    except (TypeError, ValueError):
        return False
    return (_application_documents_dir() / f"app_{app_id}.meta.json").is_file()


def _enrich_applications_with_documents(applications):
    enriched = []
    for item in applications:
        if not isinstance(item, dict):
            continue
        rec = dict(item)
        app_id = rec.get("id")
        has_local = _has_local_application_document(app_id)
        has_backend = bool(rec.get("has_business_document"))
        rec["has_local_document"] = has_local
        rec["has_viewable_document"] = has_backend or has_local
        enriched.append(rec)
    return enriched


def _enrich_platform_users(platform_users, workshop_applications, workshop_moderation):
    latest_app_by_username = {}
    for app in workshop_applications:
        if not isinstance(app, dict):
            continue
        uname = str(app.get("applicant_username", "")).strip().lower()
        if uname and uname not in latest_app_by_username:
            latest_app_by_username[uname] = app

    suspended_owners = set()
    for w in workshop_moderation:
        if isinstance(w, dict) and w.get("is_suspended"):
            owner = str(w.get("owner_username") or w.get("owner") or "").strip().lower()
            if owner:
                suspended_owners.add(owner)

    enriched = []
    for user in platform_users:
        if not isinstance(user, dict):
            continue
        rec = dict(user)
        is_active = bool(rec.get("is_active", True))
        role = str(rec.get("role", "")).strip().upper()
        uname = str(rec.get("username", "")).strip().lower()
        latest_app = latest_app_by_username.get(uname)
        app_status = (
            str(latest_app.get("status", "")).strip().upper()
            if isinstance(latest_app, dict)
            else ""
        )
        app_note = (
            str(latest_app.get("admin_note", "")).strip()
            if isinstance(latest_app, dict)
            else ""
        )

        if not is_active:
            effective_status = "inactive"
            status_label = "Inactive"
            status_badge_class = "status-rejected"
        elif uname and uname in suspended_owners:
            effective_status = "suspended"
            status_label = "Workshop Suspended"
            status_badge_class = "status-rejected"
        elif role != "WORKSHOP_OWNER" and app_status == "REJECTED":
            effective_status = "rejected"
            status_label = "Application Rejected"
            status_badge_class = "status-rejected"
        elif role != "WORKSHOP_OWNER" and app_status == "PENDING":
            effective_status = "pending"
            status_label = "Pending Approval"
            status_badge_class = "status-pending"
        else:
            effective_status = "active"
            status_label = "Active"
            status_badge_class = "status-approved"

        rec["effective_status"] = effective_status
        rec["status_label"] = status_label
        rec["status_badge_class"] = status_badge_class
        rec["application_status"] = app_status
        rec["application_note"] = app_note
        enriched.append(rec)
    return enriched


def _fetch_admin_dashboard_data(token):
    applications_status, applications_data = backend_get(
        "workshops/admin/applications/",
        token,
    )
    applications_error = ""
    if applications_status == 200:
        workshop_applications = _enrich_applications_with_documents(
            extract_api_items(applications_data)
        )
    else:
        workshop_applications = []
        applications_error = backend_error_message(
            applications_data,
            "Unable to load workshop applications from the backend.",
        )

    users_status, users_data = backend_get(
        "auth/admin/users/",
        token,
    )
    users_error = ""
    if users_status == 200:
        raw_platform_users = extract_api_items(users_data)
    else:
        raw_platform_users = []
        users_error = backend_error_message(
            users_data,
            "Unable to load platform users from the backend.",
        )

    moderation_status, moderation_data = backend_get(
        "workshops/admin/moderation/workshops/",
        token,
    )
    if moderation_status == 200:
        workshop_moderation = extract_api_items(moderation_data)
        moderation_error = ""
    else:
        workshop_moderation = []
        moderation_error = backend_error_message(
            moderation_data,
            "Unable to load workshop moderation data.",
        )

    platform_users = _enrich_platform_users(
        raw_platform_users,
        workshop_applications,
        workshop_moderation,
    )

    notif_status, notif_data = backend_get("notifications/", token)
    if notif_status == 200:
        admin_notifications = extract_api_items(notif_data)
        admin_notifications_error = ""
    else:
        admin_notifications = []
        admin_notifications_error = (
            ""
            if notif_status == 404
            else backend_error_message(
                notif_data,
                "Unable to load admin notifications.",
            )
        )

    unread_status, unread_data = backend_get(
        "notifications/unread-count/", token
    )
    admin_unread_notification_count = (
        unread_data.get("unread_count", 0)
        if unread_status == 200 and isinstance(unread_data, dict)
        else 0
    )

    # Platform-wide analytics endpoints (available on latest backend).
    appt_status, appt_data = backend_get("appointments/", token)
    platform_appointments = (
        extract_api_items(appt_data) if appt_status == 200 else []
    )

    rep_status, rep_data = backend_get("repairs/", token)
    platform_repairs = (
        extract_api_items(rep_data) if rep_status == 200 else []
    )

    inv_status, inv_data = backend_get("billing/invoices/", token)
    platform_invoices = (
        extract_api_items(inv_data) if inv_status == 200 else []
    )

    staff_status, staff_data = backend_get("staff/", token)
    platform_staff = (
        extract_api_items(staff_data) if staff_status == 200 else []
    )

    completed_repairs = sum(
        1
        for job in platform_repairs
        if isinstance(job, dict)
        and str(job.get("status", "")).upper() == "COMPLETED"
    )
    completed_appointments = sum(
        1
        for appt in platform_appointments
        if isinstance(appt, dict)
        and str(appt.get("status", "")).upper() == "COMPLETED"
    )
    platform_revenue_collected = sum(
        (
            _safe_decimal(inv.get("amount_paid"))
            for inv in platform_invoices
            if isinstance(inv, dict)
        ),
        Decimal("0.00"),
    )
    platform_balance_due = sum(
        (
            _safe_decimal(inv.get("balance_due"))
            for inv in platform_invoices
            if isinstance(inv, dict)
        ),
        Decimal("0.00"),
    )
    analytics_endpoints_partial = any(
        code == 404
        for code in (appt_status, rep_status, inv_status, staff_status)
    )

    platform_stats = {
        "total_users": len(platform_users),
        "total_workshops": len(workshop_moderation),
        "suspended_workshops": sum(
            1
            for w in workshop_moderation
            if isinstance(w, dict) and w.get("is_suspended")
        ),
        "total_staff": len(platform_staff),
        "total_appointments": len(platform_appointments),
        "completed_appointments": completed_appointments,
        "total_repairs": len(platform_repairs),
        "completed_repairs": completed_repairs,
        "total_invoices": len(platform_invoices),
        "revenue_collected": str(platform_revenue_collected),
        "balance_due": str(platform_balance_due),
        "analytics_endpoints_partial": analytics_endpoints_partial,
    }

    return {
        "workshop_applications": workshop_applications,
        "applications_error": applications_error,
        "platform_users": platform_users,
        "users_error": users_error,
        "platform_user_count": len(platform_users),
        "workshop_moderation": workshop_moderation,
        "moderation_error": moderation_error,
        "admin_notifications": admin_notifications,
        "admin_notifications_error": admin_notifications_error,
        "admin_unread_notification_count": admin_unread_notification_count,
        "platform_stats": platform_stats,
        "platform_appointments": platform_appointments[:20],
        "platform_repairs": platform_repairs[:20],
        "platform_invoices": platform_invoices[:20],
    }


def _format_staff_display_name(member):
    if not isinstance(member, dict):
        return "Staff Member"
    explicit = str(member.get("name", "")).strip()
    if explicit:
        return explicit
    first = str(member.get("first_name", "")).strip()
    last = str(member.get("last_name", "")).strip()
    full_name = f"{first} {last}".strip()
    if full_name:
        return full_name
    return (
        str(member.get("username", "")).strip()
        or str(member.get("email", "")).strip()
        or f"Staff #{member.get('id', '')}"
    )


def _normalize_time_value(raw_value):
    text = str(raw_value or "").strip()
    if not text:
        return None
    match = re.match(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$", text)
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2))
    second = int(match.group(3) or "0")
    if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
        return None
    return f"{hour:02d}:{minute:02d}:{second:02d}"


def _time_to_seconds(time_str):
    parts = [int(p) for p in time_str.split(":")]
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def _safe_decimal(value, default=Decimal("0.00")):
    try:
        dec = Decimal(str(value))
        return dec if dec.is_finite() else default
    except (InvalidOperation, ValueError, TypeError):
        return default


# ---------------------------------------------------------
# ADMIN LOGIN
# ---------------------------------------------------------

def admin_login(request):
    if request.session.get("admin_authenticated"):
        return redirect("admin_dashboard")

    error_message = ""

    if request.method == "POST":
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        if not identifier or not password:
            error_message = (
                "Please enter your email/username and password."
            )
        else:
            if "@" in identifier:
                payload = {
                    "email": identifier,
                    "password": password,
                }
            else:
                payload = {
                    "username": identifier,
                    "password": password,
                }

            status_code, data = backend_post(
                "auth/login/",
                payload,
            )

            if status_code == 200:
                token = data.get("token")
                user = data.get("user") or {}

                if not token or not isinstance(user, dict):
                    error_message = (
                        "Invalid response received from the backend."
                    )
                elif user.get("role") != "ADMIN":
                    error_message = (
                        "This account does not have Admin access."
                    )
                else:
                    _clear_admin_session(request)
                    request.session.cycle_key()

                    request.session["admin_access_token"] = token
                    request.session["admin_user"] = {
                        "id": user.get("id"),
                        "username": user.get("username", ""),
                        "email": user.get("email", ""),
                        "first_name": user.get("first_name", ""),
                        "last_name": user.get("last_name", ""),
                        "role": user.get("role"),
                    }

                    request.session["admin_authenticated"] = True
                    request.session.set_expiry(8 * 60 * 60)

                    return redirect("admin_dashboard")
            else:
                error_message = backend_error_message(
                    data,
                    "Login failed. Please check your credentials.",
                )

    return render(
        request,
        "website/admin_login.html",
        {"error_message": error_message},
    )


# ---------------------------------------------------------
# ADMIN DASHBOARD
# ---------------------------------------------------------

def admin_dashboard(request):
    token = request.session.get("admin_access_token")

    if not request.session.get("admin_authenticated") or not token:
        return redirect("admin_login")

    status_code, profile = backend_get(
        "auth/profile/",
        token,
    )

    if status_code == 200 and profile.get("role") == "ADMIN":
        request.session["admin_user"] = {
            "id": profile.get("id"),
            "username": profile.get("username", ""),
            "email": profile.get("email", ""),
            "first_name": profile.get("first_name", ""),
            "last_name": profile.get("last_name", ""),
            "role": profile.get("role"),
        }

        context = _fetch_admin_dashboard_data(token)
        context["admin_user"] = request.session["admin_user"]

        return render(
            request,
            "admin/dashboard.html",
            context,
        )

    _clear_admin_session(request)

    if status_code == 503:
        request.session["admin_login_error"] = (
            "Cannot connect to the backend. Please try again."
        )

    return redirect("admin_login")


def admin_live_status(request):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    token = request.session.get("admin_access_token")
    if not request.session.get("admin_authenticated") or not token:
        return JsonResponse(
            {
                "success": False,
                "authenticated": False,
                "message": "Admin session expired. Please login again.",
                "redirect_url": reverse("admin_login"),
            },
            status=401,
        )

    status_code, profile = backend_get("auth/profile/", token)
    if status_code == 401 or (status_code == 200 and profile.get("role") != "ADMIN"):
        _clear_admin_session(request)
        return JsonResponse(
            {
                "success": False,
                "authenticated": False,
                "message": "Admin session expired. Please login again.",
                "redirect_url": reverse("admin_login"),
            },
            status=401,
        )
    if status_code != 200:
        return JsonResponse(
            {
                "success": False,
                "message": backend_error_message(
                    profile, "Unable to sync admin status from backend."
                ),
            },
            status=status_code if 400 <= status_code <= 599 else 503,
        )

    data = _fetch_admin_dashboard_data(token)
    return JsonResponse(
        {
            "success": True,
            "authenticated": True,
            "applications": data["workshop_applications"],
            "applications_error": data["applications_error"],
            "moderation": data["workshop_moderation"],
            "moderation_error": data["moderation_error"],
            "platform_users": data["platform_users"],
            "users_error": data["users_error"],
            "notifications": data["admin_notifications"],
            "notifications_error": data["admin_notifications_error"],
            "unread_notification_count": data["admin_unread_notification_count"],
            "platform_stats": data["platform_stats"],
            "platform_appointments": data["platform_appointments"],
            "platform_repairs": data["platform_repairs"],
            "platform_invoices": data["platform_invoices"],
        }
    )




# ---------------------------------------------------------
# ADMIN WORKSHOP MODERATION PROXY
# ---------------------------------------------------------

@require_POST
def admin_workshop_moderation_action(request, workshop_id, action):
    token = request.session.get("admin_access_token")
    if not request.session.get("admin_authenticated") or not token:
        return JsonResponse(
            {"success": False, "message": "Admin session expired. Please login again."},
            status=401,
        )

    if action not in ("suspend", "reactivate"):
        return JsonResponse({"success": False, "message": "Invalid moderation action."}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"success": False, "message": "Invalid request data."}, status=400)

    if not isinstance(payload, dict):
        return JsonResponse({"success": False, "message": "Invalid request data."}, status=400)

    if action == "suspend":
        reason = str(payload.get("reason", "")).strip()
        if not reason:
            return JsonResponse(
                {"success": False, "message": "Please enter a suspension reason."},
                status=400,
            )
        if len(reason) > 1000:
            return JsonResponse(
                {"success": False, "message": "Suspension reason must not exceed 1000 characters."},
                status=400,
            )

        raw_indefinite = payload.get("indefinite", False)
        if isinstance(raw_indefinite, str):
            indefinite = raw_indefinite.strip().lower() in ("true", "1", "yes")
        else:
            indefinite = bool(raw_indefinite)

        raw_duration = payload.get("duration")
        raw_unit = payload.get("unit")
        has_duration = raw_duration not in (None, "")
        has_unit = str(raw_unit or "").strip() != ""

        if indefinite and (has_duration or has_unit):
            return JsonResponse(
                {
                    "success": False,
                    "message": (
                        "Choose either a timed suspension duration OR indefinite suspension — "
                        "both cannot be selected at the same time."
                    ),
                },
                status=400,
            )

        if indefinite:
            clean_payload = {"reason": reason, "indefinite": True}
        else:
            try:
                if isinstance(raw_duration, bool):
                    raise ValueError
                duration = int(raw_duration)
                if str(raw_duration).strip() != str(duration) and not isinstance(raw_duration, int):
                    raise ValueError
                if duration < 1 or duration > 525600:
                    raise ValueError
            except (TypeError, ValueError):
                return JsonResponse(
                    {
                        "success": False,
                        "message": "Enter a valid positive whole number for suspension duration.",
                    },
                    status=400,
                )

            unit = str(raw_unit or "").strip().lower()
            if unit not in ("minutes", "hours", "days"):
                return JsonResponse(
                    {
                        "success": False,
                        "message": "Select a valid suspension unit: minutes, hours, or days.",
                    },
                    status=400,
                )

            clean_payload = {
                "reason": reason,
                "indefinite": False,
                "duration": duration,
                "unit": unit,
            }
    else:
        reason = str(payload.get("reason", "Suspension lifted by admin")).strip()
        clean_payload = {"reason": reason or "Suspension lifted by admin"}

    endpoint = f"workshops/admin/moderation/workshops/{workshop_id}/{action}/"
    backend_status, response_data = backend_authenticated_request(
        endpoint, token, "POST", clean_payload,
    )

    if backend_status == 401:
        _clear_admin_session(request)
        return JsonResponse(
            {"success": False, "message": "Admin session expired. Please login again."},
            status=401,
        )

    success = 200 <= backend_status < 300
    return JsonResponse(
        {
            "success": success,
            "message": (
                "Workshop suspension applied successfully."
                if success and action == "suspend"
                else (
                    "Workshop reactivated successfully."
                    if success
                    else backend_error_message(response_data, "Moderation action failed.")
                )
            ),
        },
        status=backend_status if backend_status >= 400 else 200,
    )


def admin_workshop_moderation_history(request, workshop_id):
    token = request.session.get("admin_access_token")
    if not request.session.get("admin_authenticated") or not token:
        return JsonResponse(
            {"success": False, "message": "Admin session expired. Please login again."},
            status=401,
        )

    backend_status, response_data = backend_authenticated_request(
        f"workshops/admin/moderation/workshops/{workshop_id}/history/",
        token, "GET", {},
    )
    if not (200 <= backend_status < 300):
        return JsonResponse(
            {
                "success": False,
                "message": backend_error_message(response_data, "Unable to load history."),
            },
            status=backend_status,
        )
    return JsonResponse({"success": True, "history": response_data})


# ---------------------------------------------------------
# ADMIN WORKSHOP APPLICATION REVIEW
# ---------------------------------------------------------

@require_POST
def admin_workshop_application_review(request, application_id):
    token = request.session.get("admin_access_token")

    if not request.session.get("admin_authenticated") or not token:
        return JsonResponse(
            {
                "success": False,
                "message": "Admin session expired. Please login again.",
            },
            status=401,
        )

    try:
        payload = json.loads(
            request.body.decode("utf-8")
        )
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {
                "success": False,
                "message": "Invalid request data.",
            },
            status=400,
        )

    if not isinstance(payload, dict):
        return JsonResponse(
            {
                "success": False,
                "message": "Invalid request data.",
            },
            status=400,
        )

    review_status = str(
        payload.get("status", "")
    ).strip().upper()

    admin_note = str(
        payload.get("admin_note", "")
    ).strip()

    if review_status not in ("APPROVED", "REJECTED"):
        return JsonResponse(
            {
                "success": False,
                "message": "Invalid application review status.",
            },
            status=400,
        )

    if review_status == "REJECTED" and not admin_note:
        return JsonResponse(
            {
                "success": False,
                "message": "Please provide a rejection reason.",
            },
            status=400,
        )

    if review_status == "APPROVED":
        admin_note = ""

    backend_status, response_data = backend_authenticated_request(
        f"workshops/admin/applications/{application_id}/review/",
        token,
        "PATCH",
        {
            "status": review_status,
            "admin_note": admin_note,
        },
    )

    if 200 <= backend_status < 300:
        return JsonResponse(
            {
                "success": True,
                "message": (
                    "Workshop application approved successfully."
                    if review_status == "APPROVED"
                    else "Workshop application rejected successfully."
                ),
            }
        )

    return JsonResponse(
        {
            "success": False,
            "message": backend_error_message(
                response_data,
                "The backend could not process this application review.",
            ),
        },
        status=(
            backend_status
            if 400 <= backend_status <= 599
            else 502
        ),
    )


# ---------------------------------------------------------
# ADMIN WORKSHOP APPLICATION DOCUMENT & NOTIFICATIONS
# ---------------------------------------------------------

def admin_workshop_application_document(request, application_id):
    token = request.session.get("admin_access_token")
    mode = request.GET.get("mode", "download").strip().lower()
    is_inline = mode in ("inline", "view")

    if not request.session.get("admin_authenticated") or not token:
        if is_inline or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse(
                {"success": False, "message": "Admin session expired. Please login again."},
                status=401,
            )
        return redirect("admin_login")

    status_code, content, content_type, content_disposition, error_msg = (
        backend_get_binary(
            f"workshops/admin/applications/{application_id}/document/",
            token,
        )
    )

    if status_code == 401:
        _clear_admin_session(request)
        if is_inline or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse(
                {"success": False, "message": "Admin session expired. Please login again."},
                status=401,
            )
        return redirect("admin_login")

    filename = f"application_{application_id}_document"
    if status_code != 200 or not content:
        local_doc = _get_local_application_document(application_id)
        if local_doc:
            content, content_type, filename = local_doc
            content_disposition = ""
            status_code = 200
        else:
            return HttpResponse(
                error_msg or "No verification document is available for this application.",
                status=404 if status_code in (404, 503) else (status_code if 400 <= status_code <= 599 else 404),
                content_type="text/plain; charset=utf-8",
            )

    safe_filename = re.sub(r'["\r\n\\]+', "_", filename) or f"application_{application_id}_document"
    response = HttpResponse(
        content,
        content_type=content_type or "application/octet-stream",
    )
    if is_inline:
        response["Content-Disposition"] = f'inline; filename="{safe_filename}"'
        response["X-Frame-Options"] = "SAMEORIGIN"
    elif content_disposition:
        response["Content-Disposition"] = content_disposition
    else:
        response["Content-Disposition"] = f'attachment; filename="{safe_filename}"'
    return response


@require_POST
def admin_notification_mark_read(request, notification_id):
    token = request.session.get("admin_access_token")
    if not request.session.get("admin_authenticated") or not token:
        return JsonResponse(
            {"success": False, "message": "Admin session expired. Please login again."},
            status=401,
        )

    backend_status, data = backend_authenticated_request(
        f"notifications/{notification_id}/read/",
        token,
        "PATCH",
        {},
    )
    if backend_status == 401:
        _clear_admin_session(request)
        return JsonResponse(
            {"success": False, "message": "Admin session expired. Please login again."},
            status=401,
        )

    success = 200 <= backend_status < 300
    return JsonResponse(
        {
            "success": success,
            "message": (
                "Notification marked as read."
                if success
                else backend_error_message(data, "Unable to update notification.")
            ),
        },
        status=backend_status if backend_status >= 400 else 200,
    )


@require_POST
def admin_notifications_mark_all_read(request):
    token = request.session.get("admin_access_token")
    if not request.session.get("admin_authenticated") or not token:
        return JsonResponse(
            {"success": False, "message": "Admin session expired. Please login again."},
            status=401,
        )

    backend_status, data = backend_authenticated_request(
        "notifications/read-all/",
        token,
        "PATCH",
        {},
    )
    if backend_status == 401:
        _clear_admin_session(request)
        return JsonResponse(
            {"success": False, "message": "Admin session expired. Please login again."},
            status=401,
        )

    success = 200 <= backend_status < 300
    return JsonResponse(
        {
            "success": success,
            "message": (
                "All notifications marked as read."
                if success
                else backend_error_message(data, "Unable to update notifications.")
            ),
        },
        status=backend_status if backend_status >= 400 else 200,
    )


@require_POST
def admin_notification_delete(request, notification_id):
    token = request.session.get("admin_access_token")
    if not request.session.get("admin_authenticated") or not token:
        return JsonResponse(
            {"success": False, "message": "Admin session expired. Please login again."},
            status=401,
        )

    backend_status, data = backend_authenticated_request(
        f"notifications/{notification_id}/",
        token,
        "DELETE",
    )
    if backend_status == 401:
        _clear_admin_session(request)
        return JsonResponse(
            {"success": False, "message": "Admin session expired. Please login again."},
            status=401,
        )

    success = 200 <= backend_status < 300
    return JsonResponse(
        {
            "success": success,
            "message": (
                "Notification deleted."
                if success
                else backend_error_message(data, "Unable to delete notification.")
            ),
        },
        status=backend_status if backend_status >= 400 else 200,
    )


# ---------------------------------------------------------
# ADMIN LOGOUT
# ---------------------------------------------------------

@require_POST
def admin_logout(request):
    _clear_admin_session(request)
    return redirect("admin_login")
# ---------------------------------------------------------
# WORKSHOP OWNER DASHBOARD
# ---------------------------------------------------------
def workshop_dashboard(request):
    if not request.session.get("website_authenticated"):
        return redirect("qr_pairing")

    user = request.session.get("website_user", {})

    if user.get("role") != "WORKSHOP_OWNER":
        _clear_website_session(request)
        return redirect("qr_pairing")

    # Real QR-authenticated session.
    token = request.session.get("website_access_token")

    if not token:
        _clear_website_session(request)
        return redirect("qr_pairing")

    api_errors = []

    # Fetch workshops owned by this Workshop Owner.
    status_code, data = backend_get("workshops/", token)

    if status_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    if status_code != 200:
        api_errors.append(
            backend_error_message(
                data,
                "Unable to load workshops.",
            )
        )
        workshops = []
    else:
        workshops = extract_api_items(data)

    total_branches = 0
    total_active_services = 0
    total_bookings = 0
    total_repair_jobs = 0
    total_staff = 0
    total_pending_invitations = 0
    total_invoices = 0
    total_collected = Decimal("0.00")
    total_balance_due = Decimal("0.00")
    invitations_error = ""
    billing_error = ""

    # Fetch mechanic skill lookup catalog so skill IDs render as readable names.
    skills_status, skills_data = backend_get("staff/skills/", token)
    if skills_status == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")
    skill_name_by_id = {
        s.get("id"): s.get("name", "")
        for s in (extract_api_items(skills_data) if skills_status == 200 else [])
        if isinstance(s, dict)
    }

    for workshop in workshops:
        workshop_id = workshop.get("id")

        if not workshop_id:
            workshop["branches"] = []
            continue

        # Fetch workshop branches.
        status_code, branch_data = backend_get(
            f"workshops/{workshop_id}/branches/",
            token,
        )

        if status_code == 401:
            _clear_website_session(request)
            return redirect("qr_pairing")

        if status_code != 200:
            api_errors.append(
                backend_error_message(
                    branch_data,
                    "Unable to load workshop branches.",
                )
            )
            workshop["branches"] = []
            continue

        branches = extract_api_items(branch_data)
        workshop["branches"] = branches
        total_branches += len(branches)

        for branch in branches:
            branch_id = branch.get("id")

            if not branch_id:
                branch["services"] = []
                branch["departments"] = []
                branch["operating_hours"] = []
                branch["operating_hours_by_day"] = []
                branch["appointments"] = []
                branch["staff"] = []
                branch["mechanics"] = []
                branch["invitations"] = []
                branch["repair_jobs"] = []
                branch["invoices"] = []
                branch["eligible_invoice_jobs"] = []
                continue

            # Fetch branch services.
            status_code, service_data = backend_get(
                f"workshops/branches/{branch_id}/services/",
                token,
            )

            if status_code == 401:
                _clear_website_session(request)
                return redirect("qr_pairing")

            if status_code == 200:
                services = extract_api_items(service_data)
            else:
                services = []
                api_errors.append(
                    backend_error_message(
                        service_data,
                        "Unable to load branch services.",
                    )
                )

            branch["services"] = services

            total_active_services += sum(
                1
                for service in services
                if service.get("is_active")
            )

            # Fetch branch departments.
            status_code, department_data = backend_get(
                f"workshops/branches/{branch_id}/departments/",
                token,
            )

            if status_code == 401:
                _clear_website_session(request)
                return redirect("qr_pairing")

            if status_code == 200:
                branch["departments"] = extract_api_items(
                    department_data
                )
            else:
                branch["departments"] = []
                api_errors.append(
                    backend_error_message(
                        department_data,
                        "Unable to load branch departments.",
                    )
                )

            dept_name_by_id = {
                dept.get("id"): dept.get("name", "")
                for dept in branch["departments"]
                if isinstance(dept, dict)
            }

            # Fetch branch operating hours.
            status_code, hours_data = backend_get(
                f"workshops/branches/{branch_id}/operating-hours/",
                token,
            )

            if status_code == 401:
                _clear_website_session(request)
                return redirect("qr_pairing")

            if status_code == 200:
                branch["operating_hours"] = extract_api_items(
                    hours_data
                )
            else:
                branch["operating_hours"] = []
                api_errors.append(
                    backend_error_message(
                        hours_data,
                        "Unable to load branch operating hours.",
                    )
                )

            hours_map = {}
            for item in branch["operating_hours"]:
                if isinstance(item, dict) and item.get("weekday") is not None:
                    try:
                        hours_map[int(item["weekday"])] = item
                    except (TypeError, ValueError):
                        pass

            branch["operating_hours_by_day"] = []
            for day_num, day_label in WEEKDAY_CHOICES:
                rec = hours_map.get(day_num)
                opening_raw = str(rec.get("opening_time") or "") if rec else ""
                closing_raw = str(rec.get("closing_time") or "") if rec else ""
                branch["operating_hours_by_day"].append({
                    "weekday": day_num,
                    "day_name": day_label,
                    "record": rec,
                    "opening_input": opening_raw[:5] if len(opening_raw) >= 5 else "",
                    "closing_input": closing_raw[:5] if len(closing_raw) >= 5 else "",
                })

            # Fetch appointments for this branch.
            status_code, appointment_data = backend_get(
                f"appointments/?branch={branch_id}",
                token,
            )

            if status_code == 401:
                _clear_website_session(request)
                return redirect("qr_pairing")

            if status_code == 200:
                branch["appointments"] = extract_api_items(
                    appointment_data
                )
            else:
                branch["appointments"] = []
                if status_code != 404:
                    api_errors.append(
                        backend_error_message(
                            appointment_data,
                            "Unable to load branch bookings.",
                        )
                    )

            total_bookings += len(branch["appointments"])

            # Fetch branch staff for mechanic assignment and management.
            status_code, staff_data = backend_get(
                f"staff/?branch={branch_id}",
                token,
            )

            if status_code == 401:
                _clear_website_session(request)
                return redirect("qr_pairing")

            if status_code == 200:
                staff_list = extract_api_items(staff_data)
                for member in staff_list:
                    if not isinstance(member, dict):
                        continue
                    member["display_name"] = _format_staff_display_name(member)
                    dept_ids = member.get("departments") or []
                    member["department_names"] = [
                        dept_name_by_id.get(did, f"Department #{did}")
                        for did in dept_ids
                    ]
                    mprofile = member.get("mechanic_profile")
                    if isinstance(mprofile, dict):
                        raw_skills = mprofile.get("skills") or []
                        member["mechanic_skill_names"] = [
                            skill_name_by_id.get(sid, f"Skill #{sid}")
                            for sid in raw_skills
                        ]
                        member["mechanic_bio"] = str(
                            mprofile.get("bio") or ""
                        ).strip()
                    else:
                        member["mechanic_skill_names"] = []
                        member["mechanic_bio"] = ""
                    wh_map = {}
                    for wh in member.get("working_hours") or []:
                        if isinstance(wh, dict) and wh.get("weekday") is not None:
                            try:
                                wh_map[int(wh["weekday"])] = wh
                            except (TypeError, ValueError):
                                pass
                    wh_rows = []
                    for day_num, day_label in WEEKDAY_CHOICES:
                        wrec = wh_map.get(day_num)
                        s_raw = str(wrec.get("start_time") or "") if wrec else ""
                        e_raw = str(wrec.get("end_time") or "") if wrec else ""
                        wh_rows.append({
                            "weekday": day_num,
                            "day_name": day_label,
                            "record": wrec,
                            "start_input": s_raw[:5] if len(s_raw) >= 5 else "",
                            "end_input": e_raw[:5] if len(e_raw) >= 5 else "",
                        })
                    member["working_hours_by_day"] = wh_rows

                branch["staff"] = staff_list
                branch["mechanics"] = [
                    staff_member
                    for staff_member in branch["staff"]
                    if isinstance(staff_member, dict)
                    and staff_member.get("is_active")
                    and (
                        staff_member.get("position") == "MECHANIC"
                        or staff_member.get("mechanic_profile")
                    )
                ]
            else:
                branch["staff"] = []
                branch["mechanics"] = []
                if status_code != 404:
                    api_errors.append(
                        backend_error_message(
                            staff_data,
                            "Unable to load branch staff.",
                        )
                    )

            total_staff += len(branch["staff"])

            # Fetch mechanic invitations for this branch.
            inv_status, inv_data = backend_get(
                f"staff/invitations/?branch={branch_id}",
                token,
            )
            if inv_status == 401:
                _clear_website_session(request)
                return redirect("qr_pairing")
            if inv_status == 200:
                branch["invitations"] = extract_api_items(inv_data)
            else:
                branch["invitations"] = []
                if inv_status == 404 and not invitations_error:
                    invitations_error = (
                        "Mechanic invitations API is not enabled on the currently running backend."
                    )
                elif inv_status != 404 and not invitations_error:
                    invitations_error = backend_error_message(
                        inv_data,
                        "Unable to load mechanic invitations.",
                    )

            total_pending_invitations += sum(
                1
                for inv in branch["invitations"]
                if isinstance(inv, dict)
                and str(inv.get("status", "")).upper() == "PENDING"
            )

            # Fetch repair jobs for this branch.
            status_code, repair_data = backend_get(
                f"repairs/?branch={branch_id}",
                token,
            )

            if status_code == 401:
                _clear_website_session(request)
                return redirect("qr_pairing")

            if status_code == 200:
                branch["repair_jobs"] = extract_api_items(repair_data)
            else:
                branch["repair_jobs"] = []
                if status_code != 404:
                    api_errors.append(
                        backend_error_message(
                            repair_data,
                            "Unable to load repair jobs.",
                        )
                    )

            total_repair_jobs += len(branch["repair_jobs"])

            # Fetch invoices for this branch.
            bill_status, bill_data = backend_get(
                f"billing/invoices/?branch={branch_id}",
                token,
            )
            if bill_status == 401:
                _clear_website_session(request)
                return redirect("qr_pairing")
            if bill_status == 200:
                invoices = extract_api_items(bill_data)
                for inv in invoices:
                    if not isinstance(inv, dict):
                        continue
                    inv_id = inv.get("id")
                    if inv_id:
                        pay_status, pay_data = backend_get(
                            f"billing/invoices/{inv_id}/payments/",
                            token,
                        )
                        if pay_status == 401:
                            _clear_website_session(request)
                            return redirect("qr_pairing")
                        inv["payments"] = (
                            extract_api_items(pay_data)
                            if pay_status == 200
                            else []
                        )
                    else:
                        inv["payments"] = []
                    total_collected += _safe_decimal(inv.get("amount_paid"))
                    total_balance_due += _safe_decimal(inv.get("balance_due"))
                branch["invoices"] = invoices
            else:
                branch["invoices"] = []
                if bill_status == 404 and not billing_error:
                    billing_error = (
                        "Billing & invoices API is not enabled on the currently running backend."
                    )
                elif bill_status != 404 and not billing_error:
                    billing_error = backend_error_message(
                        bill_data,
                        "Unable to load branch invoices.",
                    )

            total_invoices += len(branch["invoices"])

            # Cross-link appointments <-> repair jobs <-> invoices.
            job_appointment_ids = {
                job.get("appointment")
                for job in branch["repair_jobs"]
                if isinstance(job, dict) and job.get("appointment") is not None
            }
            invoiced_job_ids = {
                inv.get("repair_job") or inv.get("repair_job_id")
                for inv in branch["invoices"]
                if isinstance(inv, dict)
            }

            for appt in branch["appointments"]:
                if isinstance(appt, dict):
                    appt["has_repair_job"] = appt.get("id") in job_appointment_ids

            eligible_invoice_jobs = []
            for job in branch["repair_jobs"]:
                if not isinstance(job, dict):
                    continue
                cur_status = str(job.get("status", "")).upper()
                job["status_label"] = REPAIR_STATUS_LABELS.get(
                    cur_status,
                    cur_status.replace("_", " ").title() or "Unknown",
                )
                job["allowed_next_statuses"] = [
                    (code, REPAIR_STATUS_LABELS.get(code, code))
                    for code in REPAIR_ALLOWED_TRANSITIONS.get(cur_status, [])
                ]
                has_inv = job.get("id") in invoiced_job_ids
                job["has_invoice"] = has_inv
                if cur_status != "CANCELLED" and not has_inv:
                    eligible_invoice_jobs.append(job)

            branch["eligible_invoice_jobs"] = eligible_invoice_jobs

    # Fetch customer chat conversations for the authenticated Workshop Owner.
    chat_status, chat_data = backend_get("chat/conversations/", token)
    if chat_status == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")
    if chat_status == 200:
        chat_conversations = extract_api_items(chat_data)
        chat_error = ""
    else:
        chat_conversations = []
        chat_error = (
            "Customer chat API is not enabled on the currently running backend."
            if chat_status == 404
            else backend_error_message(
                chat_data,
                "Unable to load customer conversations.",
            )
        )

    # Fetch roadside assistance requests for the authenticated Workshop Owner.
    assist_status, assist_data = backend_get("assistance/requests/", token)
    if assist_status == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")
    if assist_status == 200:
        assistance_requests = extract_api_items(assist_data)
        assistance_error = ""
    else:
        assistance_requests = []
        assistance_error = (
            "Roadside assistance API is not enabled on the currently running backend."
            if assist_status == 404
            else backend_error_message(
                assist_data,
                "Unable to load roadside assistance requests.",
            )
        )

    # Fetch suspension status for the authenticated Workshop Owner.
    suspension_status = None
    suspension_code, suspension_data = backend_get(
        "workshops/owner/suspension-status/",
        token,
    )

    if suspension_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    if suspension_code == 200:
        suspension_records = extract_api_items(suspension_data)
        suspension_status = next(
            (
                item for item in suspension_records
                if item.get("is_suspended")
            ),
            None,
        )

    # Fetch notifications for the authenticated Workshop Owner.
    status_code, notification_data = backend_get(
        "notifications/",
        token,
    )

    if status_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    if status_code == 200:
        notifications = extract_api_items(notification_data)
        notifications_error = ""
    else:
        # Keep the dashboard available if notifications are unavailable.
        notifications = []
        notifications_error = (
            "Notifications API is not enabled on the currently running backend."
            if status_code == 404
            else ""
        )

    status_code, unread_data = backend_get(
        "notifications/unread-count/",
        token,
    )

    if status_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    unread_notification_count = (
        unread_data.get("unread_count", 0)
        if status_code == 200 and isinstance(unread_data, dict)
        else 0
    )

    # Select the first workshop and its primary branch.
    selected_workshop = workshops[0] if workshops else None

    selected_branches = (
        selected_workshop.get("branches", [])
        if selected_workshop
        else []
    )

    selected_branch = next(
        (
            branch
            for branch in selected_branches
            if branch.get("is_primary")
        ),
        selected_branches[0] if selected_branches else None,
    )

    initial_live_fingerprint = _compute_workshop_live_fingerprint(
        workshops=workshops,
        suspension_status=suspension_status,
        unread_notification_count=unread_notification_count,
        total_branches=total_branches,
        total_active_services=total_active_services,
        total_bookings=total_bookings,
        total_repair_jobs=total_repair_jobs,
        total_staff=total_staff,
        total_pending_invitations=total_pending_invitations,
        total_invoices=total_invoices,
        total_chat_conversations=len(chat_conversations),
        total_assistance_requests=len(assistance_requests),
    )

    context = {
        "website_user": user,
        "workshops": workshops,
        "selected_workshop": selected_workshop,
        "branches": selected_branches,
        "selected_branch": selected_branch,
        "total_workshops": len(workshops),
        "total_branches": total_branches,
        "total_active_services": total_active_services,
        "total_bookings": total_bookings,
        "total_repair_jobs": total_repair_jobs,
        "total_staff": total_staff,
        "total_pending_invitations": total_pending_invitations,
        "total_invoices": total_invoices,
        "total_collected": total_collected,
        "total_balance_due": total_balance_due,
        "invitations_error": invitations_error,
        "billing_error": billing_error,
        "chat_conversations": chat_conversations,
        "total_chat_conversations": len(chat_conversations),
        "chat_error": chat_error,
        "assistance_requests": assistance_requests,
        "total_assistance_requests": len(assistance_requests),
        "assistance_error": assistance_error,
        "notifications": notifications,
        "notifications_error": notifications_error,
        "unread_notification_count": unread_notification_count,
        "suspension_status": suspension_status,
        "initial_live_fingerprint": initial_live_fingerprint,
        "weekday_choices": WEEKDAY_CHOICES,
        "staff_position_choices": STAFF_POSITION_CHOICES,
        "repair_task_status_choices": REPAIR_TASK_STATUS_CHOICES,
        "invoice_item_type_choices": INVOICE_ITEM_TYPE_CHOICES,
        "api_errors": api_errors,
        "api_error": api_errors[0] if api_errors else "",
    }

    return render(
        request,
        "workshop/dashboard.html",
        context,
    )


def _compute_workshop_live_fingerprint(
    workshops,
    suspension_status,
    unread_notification_count,
    total_branches,
    total_active_services,
    total_bookings,
    total_repair_jobs,
    total_staff,
    total_pending_invitations,
    total_invoices,
    total_chat_conversations,
    total_assistance_requests,
):
    snapshot = {
        "workshops": [
            (
                w.get("id"),
                w.get("name"),
                w.get("updated_at"),
                w.get("is_active"),
            )
            for w in workshops
            if isinstance(w, dict)
        ],
        "suspension": suspension_status or None,
        "unread": unread_notification_count,
        "counts": [
            total_branches,
            total_active_services,
            total_bookings,
            total_repair_jobs,
            total_staff,
            total_pending_invitations,
            total_invoices,
            total_chat_conversations,
            total_assistance_requests,
        ],
    }
    raw = json.dumps(snapshot, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def workshop_live_status(request):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    if not request.session.get("website_authenticated"):
        return JsonResponse(
            {
                "success": False,
                "authenticated": False,
                "redirect_url": reverse("qr_pairing"),
            },
            status=401,
        )

    user = request.session.get("website_user", {})
    token = request.session.get("website_access_token")
    if user.get("role") != "WORKSHOP_OWNER" or not token:
        _clear_website_session(request)
        return JsonResponse(
            {
                "success": False,
                "authenticated": False,
                "redirect_url": reverse("qr_pairing"),
            },
            status=401,
        )

    susp_code, susp_data = backend_get("workshops/owner/suspension-status/", token)
    if susp_code == 401:
        _clear_website_session(request)
        return JsonResponse(
            {
                "success": False,
                "authenticated": False,
                "redirect_url": reverse("qr_pairing"),
            },
            status=401,
        )
    suspension_status = None
    if susp_code == 200:
        records = extract_api_items(susp_data)
        suspension_status = next(
            (item for item in records if isinstance(item, dict) and item.get("is_suspended")),
            None,
        )

    ws_code, ws_data = backend_get("workshops/", token)
    if ws_code == 401:
        _clear_website_session(request)
        return JsonResponse(
            {
                "success": False,
                "authenticated": False,
                "redirect_url": reverse("qr_pairing"),
            },
            status=401,
        )
    workshops = extract_api_items(ws_data) if ws_code == 200 else []

    total_branches = 0
    total_active_services = 0
    total_bookings = 0
    total_repair_jobs = 0
    total_staff = 0
    total_pending_invitations = 0
    total_invoices = 0

    for workshop in workshops:
        wid = workshop.get("id") if isinstance(workshop, dict) else None
        if not wid:
            continue
        br_code, br_data = backend_get(f"workshops/{wid}/branches/", token)
        if br_code != 200:
            continue
        branches = extract_api_items(br_data)
        total_branches += len(branches)
        for branch in branches:
            bid = branch.get("id") if isinstance(branch, dict) else None
            if not bid:
                continue
            sc, sd = backend_get(f"workshops/branches/{bid}/services/", token)
            if sc == 200:
                total_active_services += sum(
                    1 for s in extract_api_items(sd) if isinstance(s, dict) and s.get("is_active")
                )
            ac, ad = backend_get(f"appointments/?branch={bid}", token)
            if ac == 200:
                total_bookings += len(extract_api_items(ad))
            rc, rd = backend_get(f"repairs/?branch={bid}", token)
            if rc == 200:
                total_repair_jobs += len(extract_api_items(rd))
            stc, std = backend_get(f"staff/?branch={bid}", token)
            if stc == 200:
                total_staff += len(extract_api_items(std))
            ic, idata = backend_get(f"staff/invitations/?branch={bid}", token)
            if ic == 200:
                total_pending_invitations += sum(
                    1
                    for inv in extract_api_items(idata)
                    if isinstance(inv, dict) and str(inv.get("status", "")).upper() == "PENDING"
                )
            bc, bd = backend_get(f"billing/invoices/?branch={bid}", token)
            if bc == 200:
                total_invoices += len(extract_api_items(bd))

    cc, cd = backend_get("chat/conversations/", token)
    total_chat_conversations = len(extract_api_items(cd)) if cc == 200 else 0

    asc, asd = backend_get("assistance/requests/", token)
    total_assistance_requests = len(extract_api_items(asd)) if asc == 200 else 0

    uc, ud = backend_get("notifications/unread-count/", token)
    unread_notification_count = (
        ud.get("unread_count", 0) if uc == 200 and isinstance(ud, dict) else 0
    )

    fingerprint = _compute_workshop_live_fingerprint(
        workshops=workshops,
        suspension_status=suspension_status,
        unread_notification_count=unread_notification_count,
        total_branches=total_branches,
        total_active_services=total_active_services,
        total_bookings=total_bookings,
        total_repair_jobs=total_repair_jobs,
        total_staff=total_staff,
        total_pending_invitations=total_pending_invitations,
        total_invoices=total_invoices,
        total_chat_conversations=total_chat_conversations,
        total_assistance_requests=total_assistance_requests,
    )

    return JsonResponse(
        {
            "success": True,
            "authenticated": True,
            "suspension_status": suspension_status,
            "unread_notification_count": unread_notification_count,
            "fingerprint": fingerprint,
        }
    )


# ---------------------------------------------------------
# WORKSHOP OWNER BOOKING MANAGEMENT
# ---------------------------------------------------------

def _booking_action_redirect():
    return redirect(
        reverse("workshop_dashboard") + "#bookings"
    )


def _booking_owner_token(request):
    if not request.session.get("website_authenticated"):
        return None

    user = request.session.get("website_user", {})

    if user.get("role") != "WORKSHOP_OWNER":
        _clear_website_session(request)
        return None


    token = request.session.get("website_access_token")

    if not token:
        _clear_website_session(request)
        return None

    return token


@require_POST
def workshop_notification_mark_read(request, notification_id):
    token = _booking_owner_token(request)
    if not token:
        return redirect("qr_pairing")

    status_code, data = backend_authenticated_request(
        f"notifications/{notification_id}/read/",
        token,
        "PATCH",
        {},
    )

    if status_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    if 200 <= status_code < 300:
        messages.success(request, "Notification marked as read.")
    else:
        messages.error(
            request,
            backend_error_message(data, "Unable to update notification."),
        )

    return redirect(reverse("workshop_dashboard") + "#notifications")


@require_POST
def workshop_notifications_mark_all_read(request):
    token = _booking_owner_token(request)
    if not token:
        return redirect("qr_pairing")

    status_code, data = backend_authenticated_request(
        "notifications/read-all/",
        token,
        "PATCH",
        {},
    )

    if status_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    if 200 <= status_code < 300:
        messages.success(request, "All notifications marked as read.")
    else:
        messages.error(
            request,
            backend_error_message(data, "Unable to update notifications."),
        )

    return redirect(reverse("workshop_dashboard") + "#notifications")


def _booking_action(request, appointment_id, action, payload=None):
    token = _booking_owner_token(request)

    if not token:

        return redirect("qr_pairing")

    endpoint = f"appointments/{appointment_id}/{action}/"

    status_code, data = backend_authenticated_request(
        endpoint,
        token,
        "POST",
        payload or {},
    )

    if status_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    if 200 <= status_code < 300:
        messages.success(
            request,
            data.get("message", "Booking updated successfully.")
            if isinstance(data, dict)
            else "Booking updated successfully.",
        )
    else:
        messages.error(
            request,
            backend_error_message(
                data,
                "Unable to update this booking.",
            ),
        )

    return _booking_action_redirect()


@require_POST
def workshop_booking_confirm(request, appointment_id):
    scheduled_datetime = request.POST.get(
        "scheduled_datetime", ""
    ).strip()

    if not scheduled_datetime:
        messages.error(
            request,
            "Please select a scheduled date and time.",
        )
        return _booking_action_redirect()

    return _booking_action(
        request,
        appointment_id,
        "confirm",
        {"scheduled_datetime": scheduled_datetime},
    )


@require_POST
def workshop_booking_reject(request, appointment_id):
    reason = request.POST.get("reason", "").strip()

    if not reason:
        messages.error(
            request,
            "A rejection reason is required.",
        )
        return _booking_action_redirect()

    return _booking_action(
        request,
        appointment_id,
        "reject",
        {"reason": reason},
    )


@require_POST
def workshop_booking_cancel(request, appointment_id):
    reason = request.POST.get("reason", "").strip()

    return _booking_action(
        request,
        appointment_id,
        "cancel",
        {"reason": reason},
    )


@require_POST
def workshop_booking_alternative(request, appointment_id):
    proposed_datetime = request.POST.get(
        "proposed_datetime", ""
    ).strip()

    if not proposed_datetime:
        messages.error(
            request,
            "Please select an alternative date and time.",
        )
        return _booking_action_redirect()

    return _booking_action(
        request,
        appointment_id,
        "alternatives",
        {"proposed_datetime": proposed_datetime},
    )


@require_POST
def workshop_booking_assign_mechanic(request, appointment_id):
    mechanic_id = request.POST.get("mechanic_id", "").strip()

    if not mechanic_id.isdigit():
        messages.error(
            request,
            "Please select a valid mechanic.",
        )
        return _booking_action_redirect()

    return _booking_action(
        request,
        appointment_id,
        "assign-mechanic",
        {"mechanic_id": int(mechanic_id)},
    )


@require_POST
def workshop_booking_start(request, appointment_id):
    return _booking_action(
        request,
        appointment_id,
        "start",
    )


@require_POST
def workshop_booking_complete(request, appointment_id):
    return _booking_action(
        request,
        appointment_id,
        "complete",
    )


# ---------------------------------------------------------
# WORKSHOP OWNER PROFILE MANAGEMENT
# ---------------------------------------------------------

def _workshop_profile_redirect():
    return redirect(
        reverse("workshop_dashboard") + "#workshop-profile"
    )


@require_POST
def workshop_create(request):
    if not request.session.get("website_authenticated"):
        return redirect("qr_pairing")

    user = request.session.get("website_user", {})

    if user.get("role") != "WORKSHOP_OWNER":
        _clear_website_session(request)
        return redirect("qr_pairing")

    token = request.session.get("website_access_token")

    if not token:
        _clear_website_session(request)
        return redirect("qr_pairing")

    name = request.POST.get("name", "").strip()

    if not name:
        messages.error(request, "Workshop name is required.")
        return _workshop_profile_redirect()

    if len(name) > 150:
        messages.error(
            request,
            "Workshop name must not exceed 150 characters.",
        )
        return _workshop_profile_redirect()

    messages.error(
        request,
        "Direct workshop creation is disabled. "
        "Workshop registration must go through Admin approval.",
    )

    return _workshop_profile_redirect()
@require_POST
def workshop_profile_edit(request, workshop_id):
    if not request.session.get("website_authenticated"):
        return redirect("qr_pairing")

    user = request.session.get("website_user", {})

    if user.get("role") != "WORKSHOP_OWNER":
        _clear_website_session(request)
        return redirect("qr_pairing")


    token = request.session.get("website_access_token")

    if not token:
        _clear_website_session(request)
        return redirect("qr_pairing")

    name = request.POST.get("name", "").strip()
    description = request.POST.get("description", "").strip()
    email = request.POST.get("email", "").strip()
    phone = request.POST.get("phone", "").strip()

    if not name:
        messages.error(request, "Workshop name is required.")
        return _workshop_profile_redirect()

    if len(name) > 255:
        messages.error(
            request,
            "Workshop name is too long.",
        )
        return _workshop_profile_redirect()

    payload = {
        "name": name,
        "description": description,
        "email": email,
        "phone": phone,
    }

    status_code, data = backend_authenticated_request(
        f"workshops/{workshop_id}/",
        token,
        "PATCH",
        payload,
    )

    if status_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    if status_code in (200, 202, 204):
        messages.success(
            request,
            "Workshop profile updated successfully.",
        )
    else:
        messages.error(
            request,
            backend_error_message(
                data,
                "Unable to update workshop profile.",
            ),
        )

    return _workshop_profile_redirect()


# ---------------------------------------------------------
# WORKSHOP OWNER SERVICE MANAGEMENT
# ---------------------------------------------------------

def _service_action_redirect():
    return redirect(
        reverse("workshop_dashboard") + "#services"
    )


def _service_owner_token(request):
    if not request.session.get("website_authenticated"):
        return None, redirect("qr_pairing")

    user = request.session.get("website_user", {})

    if user.get("role") != "WORKSHOP_OWNER":
        _clear_website_session(request)
        return None, redirect("qr_pairing")


    token = request.session.get("website_access_token")

    if not token:
        _clear_website_session(request)
        return None, redirect("qr_pairing")

    return token, None


def _service_form_payload(request):
    name = request.POST.get("name", "").strip()
    description = request.POST.get("description", "").strip()
    price_text = request.POST.get("price", "").strip()
    duration_text = request.POST.get(
        "estimated_duration_minutes", ""
    ).strip()
    department_text = request.POST.get("department", "").strip()

    if not name:
        return None, "Service name is required."

    if len(name) > 150:
        return None, "Service name cannot exceed 150 characters."

    try:
        price = Decimal(price_text)
    except (InvalidOperation, ValueError):
        return None, "Enter a valid service price."

    if not price.is_finite() or price < 0:
        return None, "Price must be a valid non-negative amount."

    if price.as_tuple().exponent < -2:
        return None, "Price can have a maximum of 2 decimal places."

    if len(price.as_tuple().digits) > 10:
        return None, "Price exceeds the allowed limit."

    try:
        duration = int(duration_text)
    except (TypeError, ValueError):
        return None, "Enter a valid service duration."

    if duration <= 0:
        return None, "Duration must be greater than zero."

    department = None

    if department_text:
        try:
            department = int(department_text)
        except ValueError:
            return None, "Select a valid department."

        if department <= 0:
            return None, "Select a valid department."

    return {
        "name": name,
        "description": description,
        "price": str(price),
        "estimated_duration_minutes": duration,
        "department": department,
    }, None


def _handle_service_api_response(
    request,
    status_code,
    data,
    success_message,
):
    if status_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    if status_code in (200, 201, 202, 204):
        messages.success(request, success_message)
    else:
        messages.error(
            request,
            backend_error_message(
                data,
                "Unable to complete the service operation.",
            ),
        )

    return _service_action_redirect()


@require_POST
def workshop_service_add(request, branch_id):
    token, response = _service_owner_token(request)

    if response:
        return response

    payload, error = _service_form_payload(request)

    if error:
        messages.error(request, error)
        return _service_action_redirect()

    status_code, data = backend_authenticated_request(
        f"workshops/branches/{branch_id}/services/",
        token,
        "POST",
        payload,
    )

    return _handle_service_api_response(
        request,
        status_code,
        data,
        "Service added successfully.",
    )


@require_POST
def workshop_service_edit(request, service_id):
    token, response = _service_owner_token(request)

    if response:
        return response

    payload, error = _service_form_payload(request)

    if error:
        messages.error(request, error)
        return _service_action_redirect()

    status_code, data = backend_authenticated_request(
        f"workshops/services/{service_id}/",
        token,
        "PATCH",
        payload,
    )

    return _handle_service_api_response(
        request,
        status_code,
        data,
        "Service updated successfully.",
    )


@require_POST
def workshop_service_deactivate(request, service_id):
    token, response = _service_owner_token(request)

    if response:
        return response

    status_code, data = backend_authenticated_request(
        f"workshops/services/{service_id}/",
        token,
        "DELETE",
    )

    return _handle_service_api_response(
        request,
        status_code,
        data,
        "Service deactivated successfully.",
    )


# ---------------------------------------------------------
# ORIGINAL QR PAIRING
# ---------------------------------------------------------


# ---------------------------------------------------------
# WORKSHOP OWNER WEBSITE AUTHENTICATION
# ---------------------------------------------------------

def _start_workshop_owner_session(request, token, user):
    _clear_website_session(request)
    request.session.cycle_key()

    request.session["website_access_token"] = token
    request.session["website_user"] = {
        "id": user.get("id"),
        "username": user.get("username", ""),
        "email": user.get("email", ""),
        "first_name": user.get("first_name", ""),
        "last_name": user.get("last_name", ""),
        "role": user.get("role"),
    }
    request.session["website_authenticated"] = True
    request.session.set_expiry(8 * 60 * 60)


def workshop_owner_login(request):
    if request.session.get("website_authenticated"):
        user = request.session.get("website_user", {})
        if user.get("role") == "WORKSHOP_OWNER":
            return redirect("workshop_dashboard")
        _clear_website_session(request)

    error_message = ""

    if request.method == "POST":
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        if not identifier or not password:
            error_message = "Please enter your email/username and password."
        else:
            payload = (
                {"email": identifier, "password": password}
                if "@" in identifier
                else {"username": identifier, "password": password}
            )

            status_code, data = backend_post("auth/login/", payload)

            if status_code == 200:
                token = data.get("token")
                user = data.get("user") or {}

                if not token or not isinstance(user, dict):
                    error_message = "Invalid response received from the backend."
                elif user.get("role") == "CUSTOMER":
                    _start_workshop_owner_session(request, token, user)
                    return redirect("workshop_application_status")
                elif user.get("role") == "WORKSHOP_OWNER":
                    _start_workshop_owner_session(request, token, user)
                    return redirect("workshop_dashboard")
                else:
                    error_message = (
                        "This account cannot access the Workshop Owner portal."
                    )
            else:
                error_message = backend_error_message(
                    data,
                    "Login failed. Please check your credentials.",
                )

    return render(request, "website/qr_pairing.html", {
        "active_tab": "login",
        "error_message": error_message,
    })


def workshop_owner_register(request):
    error_message = ""
    success_message = ""

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        password = request.POST.get("password", "")
        password_confirm = request.POST.get("password_confirm", "")

        business_name = request.POST.get("business_name", "").strip()
        business_email = request.POST.get("business_email", "").strip()
        business_phone = request.POST.get("business_phone", "").strip()
        business_address = request.POST.get("business_address", "").strip()
        city = request.POST.get("city", "").strip()
        description = request.POST.get("description", "").strip()
        business_document = request.FILES.get("business_document")

        required = [
            username, email, first_name, last_name, password,
            password_confirm, business_name, business_email,
            business_phone, business_address, city,
        ]

        if not all(required):
            error_message = "Please complete all required fields."
        elif password != password_confirm:
            error_message = "Passwords do not match."
        elif len(password) < 8:
            error_message = "Password must contain at least 8 characters."
        else:
            doc_valid, doc_error = _validate_business_document(business_document)
            if not doc_valid:
                error_message = doc_error
            else:
                raw_doc_bytes = _read_uploaded_file_bytes(business_document)
                registration_payload = {
                    "username": username,
                    "email": email,
                    "first_name": first_name,
                    "last_name": last_name,
                    "password": password,
                    "password_confirm": password_confirm,
                }

                register_status, register_data = backend_post(
                    "auth/register/",
                    registration_payload,
                )

                if register_status not in (200, 201):
                    error_message = backend_error_message(
                        register_data,
                        "Registration failed. Please check your details.",
                    )
                else:
                    login_status, login_data = backend_post(
                        "auth/login/",
                        {"email": email, "password": password},
                    )

                    token = login_data.get("token") if isinstance(login_data, dict) else None
                    user = login_data.get("user") or {} if isinstance(login_data, dict) else {}

                    if login_status != 200 or not token or not isinstance(user, dict):
                        error_message = (
                            "Your account was created, but we could not submit "
                            "the workshop application automatically. Please try "
                            "logging in or contact the administrator."
                        )
                    elif user.get("role") != "CUSTOMER":
                        error_message = (
                            "Your account was created, but its current role does "
                            "not allow a new workshop application."
                        )
                    else:
                        application_payload = {
                            "business_name": business_name,
                            "business_email": business_email,
                            "business_phone": business_phone,
                            "business_address": business_address,
                            "city": city,
                            "description": description,
                            "business_document": business_document,
                        }

                        app_status, app_data = backend_authenticated_request(
                            "workshops/applications/",
                            token,
                            "POST",
                            application_payload,
                        )

                        if app_status in (200, 201):
                            created_app_id = (
                                app_data.get("id")
                                if isinstance(app_data, dict)
                                else None
                            )
                            if created_app_id:
                                _save_local_application_document(
                                    created_app_id,
                                    business_document,
                                    raw_doc_bytes,
                                )
                            success_message = (
                                "Your account and workshop application have been "
                                "submitted successfully. Your application is pending "
                                "Admin approval. You can log in to the Workshop "
                                "Owner Dashboard after approval."
                            )
                        else:
                            error_message = (
                                "Your account was created, but the workshop "
                                "application was not submitted: "
                                + backend_error_message(
                                    app_data,
                                    "Please sign in and contact the administrator."
                                )
                            )

    return render(request, "website/qr_pairing.html", {
        "active_tab": "register",
        "error_message": error_message,
        "success_message": success_message,
    })

def workshop_application_status(request):
    user = request.session.get("website_user", {})

    if not request.session.get("website_authenticated"):
        return redirect("workshop_owner_login")

    if user.get("role") == "WORKSHOP_OWNER":
        return redirect("workshop_dashboard")

    if user.get("role") != "CUSTOMER":
        _clear_website_session(request)
        return redirect("workshop_owner_login")

    token = request.session.get("website_access_token")
    if not token:
        _clear_website_session(request)
        return redirect("workshop_owner_login")

    error_message = ""
    success_message = ""

    status_code, application_data = backend_get(
        "workshops/applications/",
        token,
    )

    applications = extract_api_items(application_data) if status_code == 200 else []
    latest_application = applications[0] if applications else None

    if status_code != 200:
        error_message = backend_error_message(
            application_data,
            "Could not load your application status. Please sign in again.",
        )

    if request.method == "POST":
        current_status = (
            str(latest_application.get("status", "")).upper()
            if isinstance(latest_application, dict)
            else ""
        )

        if current_status not in ("", "REJECTED"):
            error_message = (
                "A new application can only be submitted when you have no "
                "existing application or your previous application was rejected."
            )
        else:
            business_name = request.POST.get("business_name", "").strip()
            business_email = request.POST.get("business_email", "").strip()
            business_phone = request.POST.get("business_phone", "").strip()
            business_address = request.POST.get("business_address", "").strip()
            city = request.POST.get("city", "").strip()
            description = request.POST.get("description", "").strip()
            business_document = request.FILES.get("business_document")

            if not all([
                business_name, business_email, business_phone,
                business_address, city, business_document,
            ]):
                error_message = "Complete all required fields and upload the business document."
            else:
                doc_valid, doc_error = _validate_business_document(business_document)
                if not doc_valid:
                    error_message = doc_error
                else:
                    raw_doc_bytes = _read_uploaded_file_bytes(business_document)
                    payload = {
                        "business_name": business_name,
                        "business_email": business_email,
                        "business_phone": business_phone,
                        "business_address": business_address,
                        "city": city,
                        "description": description,
                        "business_document": business_document,
                    }
                    submit_status, submit_data = backend_authenticated_request(
                        "workshops/applications/",
                        token,
                        "POST",
                        payload,
                    )

                    if submit_status in (200, 201):
                        submitted_app_id = (
                            submit_data.get("id")
                            if isinstance(submit_data, dict)
                            else None
                        )
                        if submitted_app_id:
                            _save_local_application_document(
                                submitted_app_id,
                                business_document,
                                raw_doc_bytes,
                            )
                        success_message = "Your new workshop application has been submitted and is pending Admin approval."
                        status_code, application_data = backend_get(
                            "workshops/applications/",
                            token,
                        )
                        applications = extract_api_items(application_data) if status_code == 200 else []
                        latest_application = applications[0] if applications else submit_data
                    else:
                        error_message = backend_error_message(
                            submit_data,
                            "Application submission failed. Please check your details and try again.",
                        )

    return render(request, "website/application_status.html", {
        "applications": applications,
        "latest_application": latest_application,
        "error_message": error_message,
        "success_message": success_message,
    })


def workshop_application_live_status(request):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    if not request.session.get("website_authenticated"):
        return JsonResponse(
            {"success": False, "authenticated": False, "redirect_url": reverse("workshop_owner_login")},
            status=401,
        )

    token = request.session.get("website_access_token")
    if not token:
        _clear_website_session(request)
        return JsonResponse(
            {"success": False, "authenticated": False, "redirect_url": reverse("workshop_owner_login")},
            status=401,
        )

    prof_code, prof_data = backend_get("auth/profile/", token)
    if prof_code == 401:
        _clear_website_session(request)
        return JsonResponse(
            {"success": False, "authenticated": False, "redirect_url": reverse("workshop_owner_login")},
            status=401,
        )

    if prof_code == 200 and isinstance(prof_data, dict) and prof_data.get("role") == "WORKSHOP_OWNER":
        request.session["website_user"] = {
            "id": prof_data.get("id"),
            "username": prof_data.get("username", ""),
            "email": prof_data.get("email", ""),
            "first_name": prof_data.get("first_name", ""),
            "last_name": prof_data.get("last_name", ""),
            "role": prof_data.get("role"),
        }
        return JsonResponse(
            {
                "success": True,
                "approved_redirect": reverse("workshop_dashboard"),
                "latest_application": {"status": "APPROVED"},
            }
        )

    app_code, app_data = backend_get("workshops/applications/", token)
    apps = extract_api_items(app_data) if app_code == 200 else []
    latest_app = apps[0] if apps else None
    return JsonResponse(
        {
            "success": True,
            "approved_redirect": "",
            "latest_application": latest_app,
        }
    )


def qr_pairing(request):
    if request.session.get("website_authenticated"):
        user = request.session.get("website_user", {})

        if user.get("role") == "WORKSHOP_OWNER":
            return redirect("workshop_dashboard")
        if user.get("role") == "CUSTOMER":
            return redirect("workshop_application_status")

        _clear_website_session(request)

    return render(request, "website/qr_pairing.html")


@require_POST
def pairing_generate(request):
    status_code, data = backend_post(
        "auth/website-pairing/generate/",
        {},
    )

    if status_code != 201 or not data.get("code"):
        return JsonResponse(
            {"detail": data.get("detail", "QR generation failed.")},
            status=status_code if status_code >= 400 else 502,
        )

    code = data["code"]

    request.session["website_pairing_code"] = code
    request.session.set_expiry(300)

    return JsonResponse({
        "qr_image": make_qr_data_uri(code),
        "expires_in_seconds": data.get("expires_in_seconds", 300),
    })


@require_POST
def pairing_exchange(request):
    code = request.session.get("website_pairing_code")

    if not code:
        return JsonResponse(
            {
                "detail": (
                    "Pairing session expired. Generate a new QR code."
                )
            },
            status=400,
        )

    status_code, data = backend_post(
        "auth/website-pairing/exchange/",
        {"code": code},
    )

    if status_code == 202:
        return JsonResponse({
            "status": "pending",
            "message": "Waiting for Workshop Owner approval.",
        }, status=202)

    if status_code != 200 or not data.get("token"):
        request.session.pop("website_pairing_code", None)

        return JsonResponse({
            "status": "failed",
            "detail": data.get(
                "detail",
                "Pairing failed or expired.",
            ),
        }, status=status_code if status_code >= 400 else 502)

    user = data.get("user") or {}

    if user.get("role") != "WORKSHOP_OWNER":
        _clear_website_session(request)
        return JsonResponse(
            {
                "detail": (
                    "Only Workshop Owners can access this website."
                )
            },
            status=403,
        )

    request.session.cycle_key()

    request.session["website_access_token"] = data["token"]
    request.session["website_user"] = user
    request.session["website_authenticated"] = True
    request.session.pop("website_pairing_code", None)

    request.session.set_expiry(8 * 60 * 60)

    return JsonResponse({
        "status": "authenticated",
        "redirect_url": reverse("workshop_dashboard"),
    })


@require_POST
def website_logout(request):
    _clear_website_session(request)
    return redirect("qr_pairing")
# WORKSHOP BRANCH MANAGEMENT
# ---------------------------------------------------------

def _branch_action_redirect():
    return redirect(
        reverse("workshop_dashboard") + "#workshop-profile"
    )


def _branch_owner_token(request):
    if not request.session.get("website_authenticated"):
        return None, redirect("qr_pairing")

    user = request.session.get("website_user", {})

    if user.get("role") != "WORKSHOP_OWNER":
        _clear_website_session(request)
        return None, redirect("qr_pairing")


    token = request.session.get("website_access_token")

    if not token:
        _clear_website_session(request)
        return None, redirect("qr_pairing")

    return token, None


def _branch_form_payload(request):
    name = request.POST.get("name", "").strip()
    address = request.POST.get("address", "").strip()
    city = request.POST.get("city", "").strip()
    phone = request.POST.get("phone", "").strip()
    email = request.POST.get("email", "").strip()

    if not name:
        return None, "Branch name is required."

    if len(name) > 150:
        return None, "Branch name cannot exceed 150 characters."

    if len(city) > 100:
        return None, "City cannot exceed 100 characters."

    if len(phone) > 30:
        return None, "Phone cannot exceed 30 characters."

    if email and (
        "@" not in email
        or email.startswith("@")
        or email.endswith("@")
    ):
        return None, "Enter a valid branch email address."

    return {
        "name": name,
        "address": address,
        "city": city,
        "phone": phone,
        "email": email,
        "is_primary": request.POST.get("is_primary") == "on",
    }, None


def _handle_branch_api_response(
    request,
    status_code,
    data,
    success_message,
):
    if status_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    if status_code in (200, 201, 202, 204):
        messages.success(request, success_message)
    else:
        messages.error(
            request,
            backend_error_message(
                data,
                "Unable to complete the branch operation.",
            ),
        )

    return _branch_action_redirect()


@require_POST
def workshop_branch_add(request, workshop_id):
    token, response = _branch_owner_token(request)

    if response:
        return response

    payload, error = _branch_form_payload(request)

    if error:
        messages.error(request, error)
        return _branch_action_redirect()

    status_code, data = backend_authenticated_request(
        f"workshops/{workshop_id}/branches/",
        token,
        "POST",
        payload,
    )

    return _handle_branch_api_response(
        request,
        status_code,
        data,
        "Branch added successfully.",
    )


@require_POST
def workshop_branch_edit(request, branch_id):
    token, response = _branch_owner_token(request)

    if response:
        return response

    payload, error = _branch_form_payload(request)

    if error:
        messages.error(request, error)
        return _branch_action_redirect()

    status_code, data = backend_authenticated_request(
        f"workshops/branches/{branch_id}/",
        token,
        "PATCH",
        payload,
    )

    return _handle_branch_api_response(
        request,
        status_code,
        data,
        "Branch updated successfully.",
    )


@require_POST
def workshop_branch_deactivate(request, branch_id):
    token, response = _branch_owner_token(request)

    if response:
        return response

    status_code, data = backend_authenticated_request(
        f"workshops/branches/{branch_id}/",
        token,
        "DELETE",
    )

    return _handle_branch_api_response(
        request,
        status_code,
        data,
        "Branch deactivated successfully.",
    )


# ---------------------------------------------------------
# SHARED WORKSHOP OWNER ACTION HELPERS
# ---------------------------------------------------------

def _dashboard_section_redirect(section):
    return redirect(reverse("workshop_dashboard") + f"#{section}")


def _handle_owner_api_response(
    request,
    status_code,
    data,
    success_message,
    fallback_error,
    section,
):
    if status_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    if 200 <= status_code < 300:
        messages.success(request, success_message)
    else:
        messages.error(
            request,
            backend_error_message(data, fallback_error),
        )

    return _dashboard_section_redirect(section)


# ---------------------------------------------------------
# WORKSHOP OWNER NOTIFICATION DELETE
# ---------------------------------------------------------

@require_POST
def workshop_notification_delete(request, notification_id):
    token = _booking_owner_token(request)
    if not token:
        return redirect("qr_pairing")

    status_code, data = backend_authenticated_request(
        f"notifications/{notification_id}/",
        token,
        "DELETE",
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Notification deleted.",
        "Unable to delete notification.",
        "notifications",
    )


# ---------------------------------------------------------
# WORKSHOP DEPARTMENT MANAGEMENT
# ---------------------------------------------------------

def _department_form_payload(request):
    name = request.POST.get("name", "").strip()
    description = request.POST.get("description", "").strip()

    if not name:
        return None, "Department name is required."

    if len(name) > 100:
        return None, "Department name cannot exceed 100 characters."

    return {"name": name, "description": description}, None


@require_POST
def workshop_department_add(request, branch_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    payload, error = _department_form_payload(request)
    if error:
        messages.error(request, error)
        return _dashboard_section_redirect("workshop-management")

    status_code, data = backend_authenticated_request(
        f"workshops/branches/{branch_id}/departments/",
        token,
        "POST",
        payload,
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Department added successfully.",
        "Unable to add department.",
        "workshop-management",
    )


@require_POST
def workshop_department_edit(request, department_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    payload, error = _department_form_payload(request)
    if error:
        messages.error(request, error)
        return _dashboard_section_redirect("workshop-management")

    status_code, data = backend_authenticated_request(
        f"workshops/departments/{department_id}/",
        token,
        "PATCH",
        payload,
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Department updated successfully.",
        "Unable to update department.",
        "workshop-management",
    )


@require_POST
def workshop_department_deactivate(request, department_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    status_code, data = backend_authenticated_request(
        f"workshops/departments/{department_id}/",
        token,
        "DELETE",
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Department deactivated successfully.",
        "Unable to deactivate department.",
        "workshop-management",
    )


# ---------------------------------------------------------
# BRANCH OPERATING HOURS MANAGEMENT
# ---------------------------------------------------------

def _operating_hours_payload(request):
    weekday_text = request.POST.get("weekday", "").strip()
    try:
        weekday = int(weekday_text)
    except (TypeError, ValueError):
        return None, "Select a valid weekday."

    if weekday < 0 or weekday > 6:
        return None, "Select a valid weekday."

    is_closed = request.POST.get("is_closed") in ("on", "true", "True", "1")
    if is_closed:
        return {
            "weekday": weekday,
            "is_closed": True,
            "opening_time": None,
            "closing_time": None,
        }, None

    opening_time = _normalize_time_value(request.POST.get("opening_time"))
    closing_time = _normalize_time_value(request.POST.get("closing_time"))

    if not opening_time or not closing_time:
        return None, "Opening and closing times are required when the branch is open."

    if _time_to_seconds(closing_time) <= _time_to_seconds(opening_time):
        return None, "Closing time must be later than opening time."

    return {
        "weekday": weekday,
        "is_closed": False,
        "opening_time": opening_time,
        "closing_time": closing_time,
    }, None


@require_POST
def workshop_operating_hours_add(request, branch_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    payload, error = _operating_hours_payload(request)
    if error:
        messages.error(request, error)
        return _dashboard_section_redirect("workshop-management")

    status_code, data = backend_authenticated_request(
        f"workshops/branches/{branch_id}/operating-hours/",
        token,
        "POST",
        payload,
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Operating hours saved successfully.",
        "Unable to save operating hours.",
        "workshop-management",
    )


@require_POST
def workshop_operating_hours_edit(request, hours_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    payload, error = _operating_hours_payload(request)
    if error:
        messages.error(request, error)
        return _dashboard_section_redirect("workshop-management")

    status_code, data = backend_authenticated_request(
        f"workshops/operating-hours/{hours_id}/",
        token,
        "PATCH",
        payload,
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Operating hours updated successfully.",
        "Unable to update operating hours.",
        "workshop-management",
    )


@require_POST
def workshop_operating_hours_delete(request, hours_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    status_code, data = backend_authenticated_request(
        f"workshops/operating-hours/{hours_id}/",
        token,
        "DELETE",
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Operating hours removed.",
        "Unable to remove operating hours.",
        "workshop-management",
    )


# ---------------------------------------------------------
# STAFF, INVITATIONS & WORKING HOURS MANAGEMENT
# ---------------------------------------------------------

@require_POST
def workshop_staff_invite(request, branch_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    email = request.POST.get("email", "").strip().lower()
    if not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        messages.error(request, "Please enter a valid mechanic email address.")
        return _dashboard_section_redirect("mechanics")

    status_code, data = backend_authenticated_request(
        "staff/invitations/",
        token,
        "POST",
        {"branch_id": branch_id, "email": email},
    )

    if status_code == 401:
        _clear_website_session(request)
        return redirect("qr_pairing")

    if 200 <= status_code < 300:
        acc_token = (
            data.get("acceptance_token")
            if isinstance(data, dict)
            else None
        )
        msg = "Mechanic invitation created successfully."
        if acc_token:
            msg = f"Mechanic invitation created. Acceptance token: {acc_token}"
        messages.success(request, msg)
    else:
        messages.error(
            request,
            backend_error_message(data, "Unable to create mechanic invitation."),
        )

    return _dashboard_section_redirect("mechanics")


@require_POST
def workshop_staff_invitation_revoke(request, invitation_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    status_code, data = backend_authenticated_request(
        f"staff/invitations/{invitation_id}/revoke/",
        token,
        "POST",
        {},
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Invitation revoked successfully.",
        "Unable to revoke invitation.",
        "mechanics",
    )


@require_POST
def workshop_staff_edit(request, staff_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    position = request.POST.get("position", "").strip().upper()
    valid_positions = {choice[0] for choice in STAFF_POSITION_CHOICES}
    if position not in valid_positions:
        messages.error(request, "Select a valid staff position.")
        return _dashboard_section_redirect("mechanics")

    raw_depts = request.POST.getlist("departments")
    department_ids = []
    for raw_id in raw_depts:
        text = str(raw_id).strip()
        if not text:
            continue
        if not text.isdigit():
            messages.error(request, "Invalid department selection.")
            return _dashboard_section_redirect("mechanics")
        department_ids.append(int(text))

    payload = {
        "position": position,
        "departments": department_ids,
    }

    status_code, data = backend_authenticated_request(
        f"staff/{staff_id}/",
        token,
        "PATCH",
        payload,
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Staff member updated successfully.",
        "Unable to update staff member.",
        "mechanics",
    )


@require_POST
def workshop_staff_deactivate(request, staff_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    status_code, data = backend_authenticated_request(
        f"staff/{staff_id}/deactivate/",
        token,
        "POST",
        {},
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Staff member deactivated successfully.",
        "Unable to deactivate staff member.",
        "mechanics",
    )


def _staff_working_hours_payload(request):
    weekday_text = request.POST.get("weekday", "").strip()
    try:
        weekday = int(weekday_text)
    except (TypeError, ValueError):
        return None, "Select a valid weekday."

    if weekday < 0 or weekday > 6:
        return None, "Select a valid weekday."

    is_day_off = request.POST.get("is_day_off") in ("on", "true", "True", "1")
    if is_day_off:
        return {
            "weekday": weekday,
            "is_day_off": True,
            "start_time": None,
            "end_time": None,
        }, None

    start_time = _normalize_time_value(request.POST.get("start_time"))
    end_time = _normalize_time_value(request.POST.get("end_time"))

    if not start_time or not end_time:
        return None, "Start and end times are required for a working day."

    if _time_to_seconds(end_time) <= _time_to_seconds(start_time):
        return None, "End time must be later than start time."

    return {
        "weekday": weekday,
        "is_day_off": False,
        "start_time": start_time,
        "end_time": end_time,
    }, None


@require_POST
def workshop_staff_working_hours_add(request, staff_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    payload, error = _staff_working_hours_payload(request)
    if error:
        messages.error(request, error)
        return _dashboard_section_redirect("mechanics")

    status_code, data = backend_authenticated_request(
        f"staff/{staff_id}/working-hours/",
        token,
        "POST",
        payload,
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Staff working hours saved.",
        "Unable to save staff working hours.",
        "mechanics",
    )


@require_POST
def workshop_staff_working_hours_edit(request, staff_id, hours_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    payload, error = _staff_working_hours_payload(request)
    if error:
        messages.error(request, error)
        return _dashboard_section_redirect("mechanics")

    status_code, data = backend_authenticated_request(
        f"staff/{staff_id}/working-hours/{hours_id}/",
        token,
        "PATCH",
        payload,
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Staff working hours updated.",
        "Unable to update staff working hours.",
        "mechanics",
    )


@require_POST
def workshop_staff_working_hours_delete(request, staff_id, hours_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    status_code, data = backend_authenticated_request(
        f"staff/{staff_id}/working-hours/{hours_id}/",
        token,
        "DELETE",
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Staff working hours removed.",
        "Unable to remove staff working hours.",
        "mechanics",
    )


# ---------------------------------------------------------
# REPAIR JOBS, INSPECTIONS & TASKS MANAGEMENT
# ---------------------------------------------------------

@require_POST
def workshop_repair_create(request):
    token, response = _branch_owner_token(request)
    if response:
        return response

    appointment_text = request.POST.get("appointment_id", "").strip()
    if not appointment_text.isdigit():
        messages.error(request, "Select a valid confirmed or in-progress booking.")
        return _dashboard_section_redirect("bookings")

    payload = {
        "appointment_id": int(appointment_text),
        "customer_concern": request.POST.get("customer_concern", "").strip(),
        "internal_notes": request.POST.get("internal_notes", "").strip(),
    }

    mechanic_text = request.POST.get("assigned_mechanic", "").strip()
    if mechanic_text:
        if not mechanic_text.isdigit():
            messages.error(request, "Select a valid mechanic.")
            return _dashboard_section_redirect("bookings")
        payload["assigned_mechanic"] = int(mechanic_text)

    status_code, data = backend_authenticated_request(
        "repairs/",
        token,
        "POST",
        payload,
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Repair job created successfully.",
        "Unable to create repair job.",
        "jobs",
    )


@require_POST
def workshop_repair_status_update(request, repair_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    new_status = request.POST.get("status", "").strip().upper()
    note = request.POST.get("note", "").strip()

    if new_status not in REPAIR_STATUS_LABELS:
        messages.error(request, "Select a valid repair status.")
        return _dashboard_section_redirect("jobs")

    status_code, data = backend_authenticated_request(
        f"repairs/{repair_id}/status/",
        token,
        "POST",
        {"status": new_status, "note": note},
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Repair job status updated.",
        "Unable to update repair job status.",
        "jobs",
    )


@require_POST
def workshop_repair_inspection_add(request, repair_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    findings = request.POST.get("findings", "").strip()
    recommended_work = request.POST.get("recommended_work", "").strip()
    cost_text = request.POST.get("estimated_cost", "0").strip() or "0"

    if not findings:
        messages.error(request, "Inspection findings are required.")
        return _dashboard_section_redirect("jobs")

    try:
        estimated_cost = Decimal(cost_text)
    except (InvalidOperation, ValueError):
        messages.error(request, "Enter a valid estimated cost.")
        return _dashboard_section_redirect("jobs")

    if not estimated_cost.is_finite() or estimated_cost < 0:
        messages.error(request, "Estimated cost cannot be negative.")
        return _dashboard_section_redirect("jobs")

    status_code, data = backend_authenticated_request(
        f"repairs/{repair_id}/inspections/",
        token,
        "POST",
        {
            "findings": findings,
            "recommended_work": recommended_work,
            "estimated_cost": str(estimated_cost),
        },
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Inspection recorded and sent for customer approval.",
        "Unable to record inspection.",
        "jobs",
    )


@require_POST
def workshop_repair_task_add(request, repair_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    title = request.POST.get("title", "").strip()
    description = request.POST.get("description", "").strip()
    minutes_text = request.POST.get("estimated_minutes", "0").strip() or "0"
    mechanic_text = request.POST.get("assigned_mechanic", "").strip()

    if not title:
        messages.error(request, "Task title is required.")
        return _dashboard_section_redirect("jobs")

    if len(title) > 200:
        messages.error(request, "Task title cannot exceed 200 characters.")
        return _dashboard_section_redirect("jobs")

    try:
        estimated_minutes = int(minutes_text)
    except (TypeError, ValueError):
        messages.error(request, "Enter a valid estimated duration in minutes.")
        return _dashboard_section_redirect("jobs")

    if estimated_minutes < 0:
        messages.error(request, "Estimated minutes cannot be negative.")
        return _dashboard_section_redirect("jobs")

    assigned_mechanic = None
    if mechanic_text:
        if not mechanic_text.isdigit():
            messages.error(request, "Select a valid mechanic.")
            return _dashboard_section_redirect("jobs")
        assigned_mechanic = int(mechanic_text)

    payload = {
        "title": title,
        "description": description,
        "estimated_minutes": estimated_minutes,
        "assigned_mechanic": assigned_mechanic,
    }

    status_code, data = backend_authenticated_request(
        f"repairs/{repair_id}/tasks/",
        token,
        "POST",
        payload,
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Repair task added successfully.",
        "Unable to add repair task.",
        "jobs",
    )


@require_POST
def workshop_repair_task_update(request, repair_id, task_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    task_status = request.POST.get("status", "").strip().upper()
    valid_statuses = {choice[0] for choice in REPAIR_TASK_STATUS_CHOICES}
    if task_status not in valid_statuses:
        messages.error(request, "Select a valid task status.")
        return _dashboard_section_redirect("jobs")

    payload = {"status": task_status}

    if "assigned_mechanic" in request.POST:
        mechanic_text = request.POST.get("assigned_mechanic", "").strip()
        if mechanic_text:
            if not mechanic_text.isdigit():
                messages.error(request, "Select a valid mechanic.")
                return _dashboard_section_redirect("jobs")
            payload["assigned_mechanic"] = int(mechanic_text)
        else:
            payload["assigned_mechanic"] = None

    status_code, data = backend_authenticated_request(
        f"repairs/{repair_id}/tasks/{task_id}/",
        token,
        "PATCH",
        payload,
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Repair task updated successfully.",
        "Unable to update repair task.",
        "jobs",
    )


# ---------------------------------------------------------
# BILLING, INVOICES & CASH PAYMENTS
# ---------------------------------------------------------

@require_POST
def workshop_invoice_create(request):
    token, response = _branch_owner_token(request)
    if response:
        return response

    repair_job_text = request.POST.get("repair_job_id", "").strip()
    if not repair_job_text.isdigit():
        messages.error(request, "Select a valid repair job.")
        return _dashboard_section_redirect("billing")

    discount_text = request.POST.get("discount", "0").strip() or "0"
    tax_text = request.POST.get("tax", "0").strip() or "0"
    due_date = request.POST.get("due_date", "").strip() or None
    notes = request.POST.get("notes", "").strip()

    try:
        discount = Decimal(discount_text)
        tax = Decimal(tax_text)
    except (InvalidOperation, ValueError):
        messages.error(request, "Enter valid numeric values for discount and tax.")
        return _dashboard_section_redirect("billing")

    if not discount.is_finite() or discount < 0 or not tax.is_finite() or tax < 0:
        messages.error(request, "Discount and tax cannot be negative.")
        return _dashboard_section_redirect("billing")

    item_types = request.POST.getlist("item_type")
    item_descriptions = request.POST.getlist("item_description")
    item_quantities = request.POST.getlist("item_quantity")
    item_unit_prices = request.POST.getlist("item_unit_price")

    valid_item_types = {choice[0] for choice in INVOICE_ITEM_TYPE_CHOICES}
    items = []
    subtotal = Decimal("0.00")

    row_count = max(
        len(item_types),
        len(item_descriptions),
        len(item_quantities),
        len(item_unit_prices),
    )

    for idx in range(row_count):
        itype = (
            item_types[idx].strip().upper()
            if idx < len(item_types)
            else "LABOR"
        )
        desc = (
            item_descriptions[idx].strip()
            if idx < len(item_descriptions)
            else ""
        )
        qty_text = (
            item_quantities[idx].strip()
            if idx < len(item_quantities)
            else ""
        )
        price_text = (
            item_unit_prices[idx].strip()
            if idx < len(item_unit_prices)
            else ""
        )

        # Skip completely blank rows
        if not desc and not qty_text and not price_text:
            continue

        if itype not in valid_item_types:
            messages.error(request, "Select a valid invoice item type.")
            return _dashboard_section_redirect("billing")

        if not desc:
            messages.error(request, "Each invoice item requires a description.")
            return _dashboard_section_redirect("billing")

        try:
            qty = int(qty_text)
            unit_price = Decimal(price_text)
        except (TypeError, ValueError, InvalidOperation):
            messages.error(request, "Enter valid quantity and unit price for each item.")
            return _dashboard_section_redirect("billing")

        if qty <= 0:
            messages.error(request, "Item quantity must be greater than zero.")
            return _dashboard_section_redirect("billing")

        if not unit_price.is_finite() or unit_price < 0:
            messages.error(request, "Item unit price cannot be negative.")
            return _dashboard_section_redirect("billing")

        subtotal += qty * unit_price
        items.append({
            "item_type": itype,
            "description": desc,
            "quantity": qty,
            "unit_price": str(unit_price),
        })

    if not items:
        messages.error(request, "Add at least one invoice line item.")
        return _dashboard_section_redirect("billing")

    if discount > subtotal:
        messages.error(request, "Discount cannot exceed the subtotal.")
        return _dashboard_section_redirect("billing")

    if subtotal - discount + tax <= Decimal("0.00"):
        messages.error(request, "Invoice total must be greater than zero.")
        return _dashboard_section_redirect("billing")

    payload = {
        "repair_job_id": int(repair_job_text),
        "discount": str(discount),
        "tax": str(tax),
        "notes": notes,
        "items": items,
    }
    if due_date:
        payload["due_date"] = due_date

    status_code, data = backend_authenticated_request(
        "billing/invoices/",
        token,
        "POST",
        payload,
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Invoice created successfully.",
        "Unable to create invoice.",
        "billing",
    )


@require_POST
def workshop_invoice_bill_image_upload(request, invoice_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    bill_image = request.FILES.get("bill_image")
    if not bill_image:
        messages.error(request, "Please select a JPG, JPEG, or PNG bill image.")
        return _dashboard_section_redirect("billing")

    filename = str(getattr(bill_image, "name", "")).lower()
    if not (
        filename.endswith(".jpg")
        or filename.endswith(".jpeg")
        or filename.endswith(".png")
    ):
        messages.error(request, "Bill image must be a JPG, JPEG, or PNG file.")
        return _dashboard_section_redirect("billing")

    if getattr(bill_image, "size", 0) > 5 * 1024 * 1024:
        messages.error(request, "Bill image must not exceed 5 MB.")
        return _dashboard_section_redirect("billing")

    status_code, data = backend_authenticated_request(
        f"billing/invoices/{invoice_id}/bill-image/",
        token,
        "PATCH",
        {"bill_image": bill_image},
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Bill image uploaded successfully.",
        "Unable to upload bill image.",
        "billing",
    )


@require_POST
def workshop_invoice_payment_add(request, invoice_id):
    token, response = _branch_owner_token(request)
    if response:
        return response

    amount_text = request.POST.get("amount", "").strip()
    reference_number = request.POST.get("reference_number", "").strip()
    notes = request.POST.get("notes", "").strip()

    try:
        amount = Decimal(amount_text)
    except (InvalidOperation, ValueError):
        messages.error(request, "Enter a valid payment amount.")
        return _dashboard_section_redirect("billing")

    if not amount.is_finite() or amount <= Decimal("0.00"):
        messages.error(request, "Payment amount must be greater than zero.")
        return _dashboard_section_redirect("billing")

    status_code, data = backend_authenticated_request(
        f"billing/invoices/{invoice_id}/payments/",
        token,
        "POST",
        {
            "amount": str(amount),
            "reference_number": reference_number,
            "notes": notes,
        },
    )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Cash payment recorded successfully.",
        "Unable to record payment.",
        "billing",
    )


# ---------------------------------------------------------
# WORKSHOP CUSTOMER CHAT
# ---------------------------------------------------------

def workshop_chat_messages(request, conversation_id):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    token = _booking_owner_token(request)
    if not token:
        return JsonResponse(
            {"success": False, "message": "Session expired. Please login again."},
            status=401,
        )

    status_code, data = backend_get(
        f"chat/conversations/{conversation_id}/messages/",
        token,
    )

    if status_code == 401:
        _clear_website_session(request)
        return JsonResponse(
            {"success": False, "message": "Session expired. Please login again."},
            status=401,
        )

    if status_code != 200:
        return JsonResponse(
            {
                "success": False,
                "message": backend_error_message(
                    data, "Unable to load conversation messages."
                ),
            },
            status=status_code if 400 <= status_code <= 599 else 502,
        )

    return JsonResponse({
        "success": True,
        "messages": extract_api_items(data),
    })


@require_POST
def workshop_chat_send_message(request, conversation_id):
    is_ajax = (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in (request.content_type or "")
    )

    token = _booking_owner_token(request)
    if not token:
        if is_ajax:
            return JsonResponse(
                {"success": False, "message": "Session expired. Please login again."},
                status=401,
            )
        return redirect("qr_pairing")

    if "application/json" in (request.content_type or ""):
        try:
            body = json.loads(request.body.decode("utf-8") or "{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse(
                {"success": False, "message": "Invalid message payload."},
                status=400,
            )
        content = str(body.get("content", "")).strip() if isinstance(body, dict) else ""
    else:
        content = request.POST.get("content", "").strip()

    if not content:
        if is_ajax:
            return JsonResponse(
                {"success": False, "message": "Message cannot be empty."},
                status=400,
            )
        messages.error(request, "Message cannot be empty.")
        return _dashboard_section_redirect("chat")

    status_code, data = backend_authenticated_request(
        f"chat/conversations/{conversation_id}/messages/",
        token,
        "POST",
        {"content": content},
    )

    if status_code == 401:
        _clear_website_session(request)
        if is_ajax:
            return JsonResponse(
                {"success": False, "message": "Session expired. Please login again."},
                status=401,
            )
        return redirect("qr_pairing")

    if is_ajax:
        success = 200 <= status_code < 300
        return JsonResponse(
            {
                "success": success,
                "message": (
                    "Message sent."
                    if success
                    else backend_error_message(data, "Unable to send message.")
                ),
                "data": data if success else {},
            },
            status=status_code if status_code >= 400 else 201,
        )

    return _handle_owner_api_response(
        request,
        status_code,
        data,
        "Message sent.",
        "Unable to send message.",
        "chat",
    )
