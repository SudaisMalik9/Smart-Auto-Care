# Smart Auto Care — Backend

Django & Django REST Framework backend API for the Smart Auto Care platform.

## Technology Stack

- **Python** 3.13+
- **Django** 6.1.3 & **Django REST Framework** 3.18.3
- **PostgreSQL** (Psycopg 3 — sole primary database)
- **Firebase Cloud Messaging HTTP v1** (`google-auth` + `requests`, used strictly for push delivery)
- **Gmail SMTP** (asynchronous background email delivery for key business events)
- `python-dotenv` & `django-cors-headers`

---

## Completed Backend Modules

- **Accounts & Auth (`accounts/`):** Registration, login, logout (with FCM token deactivation), RBAC, web QR pairing, and secure 6-digit email OTP password reset (`request-otp`, `verify-otp`, `confirm`).
- **Customers & Maintenance (`customers/`):** Multi-vehicle management, manual vehicle service & oil-change records (`VehicleServiceRecord`), and maintenance reminders.
- **Workshops & Governance (`workshops/`):** Workshop Owner applications (magic-byte validated private documents blocked at `/media/private/...` with `403`), multi-branch approvals, operating hours, departments, services, Branch Manager invitations, suspension & re-approval lifecycle, public discovery with ratings summary, and verified 1–5 star `WorkshopReview` APIs.
- **Staff (`staff/`):** Branch mechanic/staff invitations, email onboarding, and role-scoped access.
- **Appointments (`appointments/`):** Past-date & operating-hours validated bookings, confirm/reject/reschedule/cancel workflows, mechanic assignment, and status history.
- **Repairs (`repairs/`):** Repair job tracking, inspections, cost estimates, customer approvals, tasks, post-service mileage/oil-change logging, and automatic appointment completion sync.
- **Billing (`billing/`):** Itemized invoices, payment recording, and N+1-optimized aggregations.
- **Chat & Assistance (`chat/`, `assistance/`):** Customer–workshop messaging and role-scoped roadside assistance requests.
- **Notifications (`notifications/`):** In-app notifications, async background delivery, FCM HTTP v1 push with OAuth2 token caching, policy-controlled Gmail SMTP, retry handling, and duplicate suppression.

See [../docs/api-contract.md](../docs/api-contract.md) for full request/response contracts.

---

## Project Setup

### 1. Navigate to backend

```bash
cd backend
```

### 2. Create and activate virtual environment (Windows PowerShell)

```powershell
py -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` and configure your PostgreSQL, Gmail SMTP, FCM, and async worker settings:

- **Core:** `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`
- **Database:** `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`
- **Email / Gmail SMTP:** `EMAIL_NOTIFICATIONS_ENABLED`, `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_TIMEOUT`, `DEFAULT_FROM_EMAIL`
- **Push (FCM HTTP v1):** `PUSH_NOTIFICATION_BACKEND` (`console` | `fcm` | `disabled`), `FCM_PROJECT_ID`, `FCM_SERVICE_ACCOUNT_FILE` (or `FCM_SERVICE_ACCOUNT_JSON`), `FCM_REQUEST_TIMEOUT_SECONDS`
- **Async Notification Worker:** `NOTIFICATION_ASYNC_DELIVERY` (`True` in runtime, `False` in unit tests unless explicitly tested), `NOTIFICATION_WORKER_THREADS` (default `4`), `NOTIFICATION_MAX_RETRIES` (default `2`), `NOTIFICATION_RETRY_BACKOFF_SECONDS` (default `1.0`)

### 5. Run migrations and full verification

```bash
python manage.py migrate
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --verbosity 1
```

Latest verified test suite baseline: **`308 / 308` tests passing** (`0` failed, `0` skipped).

### 6. Start development server

```bash
python manage.py runserver
```

---

## Asynchronous Push & Gmail Email Architecture

Notifications created through `notifications.services.create_notification()` persist the in-app `Notification` record inside the active transaction, enforce a duplicate suppression window, and dispatch **push and email delivery asynchronously off the HTTP request thread** via `transaction.on_commit(...)` into a managed `ThreadPoolExecutor` (`notifications/async_dispatcher.py`) with `close_old_connections()`, exponential retry, and structured failure logging:

- **Email Delivery Policy:**
  - **Emailed:** Welcome registration email, 6-digit password reset OTP, new vehicle registration, booking lifecycle (created/confirmed/rejected/cancelled/rescheduled), workshop applications, staff & Branch Manager invitations, suspension/re-approval events, invoices, and key repair approval/completion milestones.
  - **Suppressed on email (in-app + push only):** Individual chat messages, new chat conversations, intermediate repair status/task updates, and roadside assistance status updates.
- **FCM HTTP v1 Push (`PUSH_NOTIFICATION_BACKEND=fcm`):** Caches Google OAuth2 credentials across sends, retries transient 5xx/429/timeout failures, and automatically deactivates permanent `UNREGISTERED` / `404` device tokens.
- **Diagnostics:** Register a device via `POST /api/notifications/devices/`, trigger test deliveries via `POST /api/notifications/test-email/` and `POST /api/notifications/devices/test-push/`, and inspect push delivery logs at `GET /api/notifications/deliveries/`.

---

## Security Notes

- Never commit `.env`, Firebase service-account JSON files, or database dumps.
- Private application documents stored under `media/private/` are blocked from public serving with HTTP `403` in all modes (including `DEBUG=True`) and must be accessed via authenticated role-checked endpoints.
- PostgreSQL is the sole database; Firebase is **not** used as a database.
