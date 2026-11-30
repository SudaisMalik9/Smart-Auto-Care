
import base64
import json
from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import qrcode

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST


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
            data = json.loads(response.read().decode("utf-8"))
            return response.status, data

    except HTTPError as error:
        try:
            data = json.loads(error.read().decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            data = {"detail": "Backend request failed."}

        return error.code, data

    except (URLError, TimeoutError, OSError):
        return 503, {"detail": "Cannot connect to the backend server."}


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
            data = json.loads(response.read().decode("utf-8"))
            return response.status, data

    except HTTPError as error:
        try:
            data = json.loads(error.read().decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            data = {"detail": "Backend request failed."}

        return error.code, data

    except (URLError, TimeoutError, OSError):
        return 503, {"detail": "Cannot connect to the backend server."}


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


def admin_login(request):
    if request.session.get("admin_authenticated"):
        return redirect("admin_dashboard")

    error_message = ""

    if request.method == "POST":
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        if not identifier or not password:
            error_message = "Please enter your email/username and password."

        else:
            # Backend accepts either email OR username, not both.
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
                    error_message = "Invalid response received from the backend."

                elif user.get("role") != "ADMIN":
                    # Do not create a website session for other roles.
                    # Do not call backend logout here because the backend
                    # logout endpoint deletes all tokens for that account.
                    error_message = "This account does not have Admin access."

                else:
                    request.session.flush()
                    request.session.cycle_key()

                    # Store the API token on the server only.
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
    user = request.session.get("admin_user", {})

    if not request.session.get("admin_authenticated") or not token:
        return redirect("admin_login")

    # Verify the API token and Admin role with the shared backend.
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

    # Do not allow access if the token is invalid or the role has changed.
    request.session.flush()

    if status_code == 503:
        request.session["admin_login_error"] = (
            "Cannot connect to the backend. Please try again."
        )

    return redirect("admin_login")


@require_POST
def admin_logout(request):
    # Clear this website session only.
    # Backend logout currently deletes every API token for the account.
    request.session.flush()
    return redirect("admin_login")


def workshop_dashboard(request):
    if not request.session.get("website_authenticated"):
        return redirect("qr_pairing")

    user = request.session.get("website_user", {})

    if user.get("role") != "WORKSHOP_OWNER":
        request.session.flush()
        return redirect("qr_pairing")

    return render(request, "workshop/dashboard.html")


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
            {"detail": "Pairing session expired. Generate a new QR code."},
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
            "detail": data.get("detail", "Pairing failed or expired."),
        }, status=status_code if status_code >= 400 else 502)

    user = data.get("user") or {}

    if user.get("role") != "WORKSHOP_OWNER":
        request.session.flush()
        return JsonResponse(
            {"detail": "Only Workshop Owners can access this website."},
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
    request.session.flush()
    return redirect("qr_pairing")
