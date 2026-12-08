
import base64
import hmac
import json
from decimal import Decimal, InvalidOperation
from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import qrcode

from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse, HttpResponseNotAllowed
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
            data = {"detail": "Backend request failed."}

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
            data = json.loads(error.read().decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            data = {"detail": "Backend request failed."}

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


# ---------------------------------------------------------
# TEMPORARY WORKSHOP OWNER DEVELOPMENT LOGIN
# ---------------------------------------------------------

def workshop_dev_login(request):
    if not settings.DEBUG:
        return redirect("qr_pairing")

    if request.session.get("website_authenticated"):
        user = request.session.get("website_user", {})

        if user.get("role") == "WORKSHOP_OWNER":
            return redirect("workshop_dashboard")

    error = ""

    if request.method == "POST":
        username = request.POST.get("username", "")
        password = request.POST.get("password", "")

        valid_username = hmac.compare_digest(
            username,
            "workshop_demo",
        )

        valid_password = hmac.compare_digest(
            password,
            "Demo@12345",
        )

        if valid_username and valid_password:
            request.session.flush()
            request.session.cycle_key()

            request.session["website_authenticated"] = True
            request.session["website_dev_mode"] = True

            request.session["website_user"] = {
                "username": "workshop_demo",
                "first_name": "Demo Workshop Owner",
                "email": "demo@smartautocare.local",
                "role": "WORKSHOP_OWNER",
            }

            request.session.set_expiry(2 * 60 * 60)

            return redirect("workshop_dashboard")

        error = "Invalid development username or password."

    return render(
        request,
        "website/workshop_dev_login.html",
        {"error": error},
    )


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
                    request.session.flush()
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

        return render(
            request,
            "admin/dashboard.html",
            {"admin_user": request.session["admin_user"]},
        )

    request.session.flush()

    if status_code == 503:
        request.session["admin_login_error"] = (
            "Cannot connect to the backend. Please try again."
        )

    return redirect("admin_login")


@require_POST
def admin_logout(request):
    request.session.flush()
    return redirect("admin_login")


# ---------------------------------------------------------
# WORKSHOP OWNER DASHBOARD
# ---------------------------------------------------------

def workshop_dashboard(request):
    if not request.session.get("website_authenticated"):
        return redirect("qr_pairing")

    user = request.session.get("website_user", {})

    if user.get("role") != "WORKSHOP_OWNER":
        request.session.flush()
        return redirect("qr_pairing")

    # Development preview must never use a fake backend token.
    if request.session.get("website_dev_mode"):
        if not settings.DEBUG:
            request.session.flush()
            return redirect("qr_pairing")

        context = {
            "website_user": user,
            "workshops": [],
            "selected_workshop": None,
            "branches": [],
            "selected_branch": None,
            "total_workshops": 0,
            "total_branches": 0,
            "total_active_services": 0,
            "api_errors": [
                "Development preview: QR authentication is not active. "
                "Real workshop data is unavailable in this temporary mode."
            ],
            "api_error": "",
            "development_mode": True,
        }

        return render(
            request,
            "workshop/dashboard.html",
            context,
        )

    # Real QR-authenticated session.
    token = request.session.get("website_access_token")

    if not token:
        request.session.flush()
        return redirect("qr_pairing")

    api_errors = []

    # Fetch workshops owned by this Workshop Owner.
    status_code, data = backend_get("workshops/", token)

    if status_code == 401:
        request.session.flush()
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
            request.session.flush()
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
                branch["appointments"] = []
                branch["staff"] = []
                branch["mechanics"] = []
                continue

            # Fetch branch services.
            status_code, service_data = backend_get(
                f"workshops/branches/{branch_id}/services/",
                token,
            )

            if status_code == 401:
                request.session.flush()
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
                request.session.flush()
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

            # Fetch branch operating hours.
            status_code, hours_data = backend_get(
                f"workshops/branches/{branch_id}/operating-hours/",
                token,
            )

            if status_code == 401:
                request.session.flush()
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

            # Fetch appointments for this branch.
            status_code, appointment_data = backend_get(
                f"appointments/?branch={branch_id}",
                token,
            )

            if status_code == 401:
                request.session.flush()
                return redirect("qr_pairing")

            if status_code == 200:
                branch["appointments"] = extract_api_items(
                    appointment_data
                )
            else:
                branch["appointments"] = []
                api_errors.append(
                    backend_error_message(
                        appointment_data,
                        "Unable to load branch bookings.",
                    )
                )

            # Fetch branch staff for mechanic assignment.
            status_code, staff_data = backend_get(
                f"staff/?branch={branch_id}",
                token,
            )

            if status_code == 401:
                request.session.flush()
                return redirect("qr_pairing")

            if status_code == 200:
                branch["staff"] = extract_api_items(staff_data)

                branch["mechanics"] = [
                    staff_member
                    for staff_member in branch["staff"]
                    if (
                        staff_member.get("mechanic_profile")
                        and staff_member.get("is_active")
                    )
                ]
            else:
                branch["staff"] = []
                branch["mechanics"] = []
                api_errors.append(
                    backend_error_message(
                        staff_data,
                        "Unable to load branch staff.",
                    )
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

    context = {
        "website_user": user,
        "workshops": workshops,
        "selected_workshop": selected_workshop,
        "branches": selected_branches,
        "selected_branch": selected_branch,
        "total_workshops": len(workshops),
        "total_branches": total_branches,
        "total_active_services": total_active_services,
        "api_errors": api_errors,
        "api_error": api_errors[0] if api_errors else "",
        "development_mode": False,
    }

    return render(
        request,
        "workshop/dashboard.html",
        context,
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
        request.session.flush()
        return None

    if request.session.get("website_dev_mode"):
        messages.error(
            request,
            "Booking management requires QR authentication.",
        )
        return None

    token = request.session.get("website_access_token")

    if not token:
        request.session.flush()
        return None

    return token


def _booking_action(request, appointment_id, action, payload=None):
    token = _booking_owner_token(request)

    if not token:
        if request.session.get("website_dev_mode"):
            return _booking_action_redirect()

        return redirect("qr_pairing")

    endpoint = f"appointments/{appointment_id}/{action}/"

    status_code, data = backend_authenticated_request(
        endpoint,
        token,
        "POST",
        payload or {},
    )

    if status_code == 401:
        request.session.flush()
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
def workshop_profile_edit(request, workshop_id):
    if not request.session.get("website_authenticated"):
        return redirect("qr_pairing")

    user = request.session.get("website_user", {})

    if user.get("role") != "WORKSHOP_OWNER":
        request.session.flush()
        return redirect("qr_pairing")

    if request.session.get("website_dev_mode"):
        messages.error(
            request,
            "Profile management requires QR authentication. "
            "Development Login cannot change real backend data.",
        )
        return _workshop_profile_redirect()

    token = request.session.get("website_access_token")

    if not token:
        request.session.flush()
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
        request.session.flush()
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
        request.session.flush()
        return None, redirect("qr_pairing")

    if request.session.get("website_dev_mode"):
        messages.error(
            request,
            "Service management requires QR authentication. "
            "Development Login cannot change real backend data.",
        )
        return None, _service_action_redirect()

    token = request.session.get("website_access_token")

    if not token:
        request.session.flush()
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
        request.session.flush()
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

def qr_pairing(request):
    if request.session.get("website_authenticated"):
        user = request.session.get("website_user", {})

        if user.get("role") == "WORKSHOP_OWNER":
            return redirect("workshop_dashboard")

        request.session.flush()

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
        request.session.flush()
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
    request.session.pop("website_dev_mode", None)

    request.session.set_expiry(8 * 60 * 60)

    return JsonResponse({
        "status": "authenticated",
        "redirect_url": reverse("workshop_dashboard"),
    })


@require_POST
def website_logout(request):
    is_development_session = request.session.get(
        "website_dev_mode",
        False,
    )

    request.session.flush()

    if is_development_session:
        return redirect("workshop_dev_login")

    return redirect("qr_pairing")
# ---------------------------------------------------------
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
        request.session.flush()
        return None, redirect("qr_pairing")

    if request.session.get("website_dev_mode"):
        messages.error(
            request,
            "Branch management requires QR authentication. "
            "Development Login cannot change real backend data.",
        )
        return None, _branch_action_redirect()

    token = request.session.get("website_access_token")

    if not token:
        request.session.flush()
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
        request.session.flush()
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
