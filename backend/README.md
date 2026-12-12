# Smart Auto Care — Backend

Django & Django REST Framework backend API for the Smart Auto Care platform.

## Technology Stack

- Python 3.13+
- Django 6.1.3
- Django REST Framework 3.18.3
- PostgreSQL (Psycopg 3)
- Firebase Cloud Messaging HTTP v1 (`google-auth` + `requests`, used **only** for push delivery; PostgreSQL remains the sole database)
- `python-dotenv` & `django-cors-headers`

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

Copy `.env.example` to `.env` and set your PostgreSQL and optional FCM settings:

- `SECRET_KEY`
- `DEBUG` (`True` locally, `False` in production)
- `ALLOWED_HOSTS` (comma-separated, e.g. `localhost,127.0.0.1,192.168.1.50`)
- `CORS_ALLOWED_ORIGINS` (optional comma-separated list)
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`
- `PUSH_NOTIFICATION_BACKEND` (`console` | `fcm` | `disabled`)
- `FCM_PROJECT_ID`, `FCM_SERVICE_ACCOUNT_FILE` (or `FCM_SERVICE_ACCOUNT_JSON`)

### 5. Run migrations and verify

```bash
python manage.py migrate
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --verbosity 2
```

### 6. Start development server

```bash
python manage.py runserver
```

## Push Notifications (FCM HTTP v1)

Every business event routed through `notifications.services.create_notification()` creates an in-app `Notification` record inside the active database transaction and schedules push delivery via `transaction.on_commit(...)`:

- **Local / CI default (`PUSH_NOTIFICATION_BACKEND=console`):** Logs structured FCM HTTP v1 payloads and records `PushDeliveryLog` entries with no external network calls.
- **Production (`PUSH_NOTIFICATION_BACKEND=fcm`):** Authenticates via Google OAuth2 service-account credentials against `https://fcm.googleapis.com/v1/projects/{FCM_PROJECT_ID}/messages:send`, records `provider_message_id`, and automatically deactivates `UNREGISTERED` / invalid device tokens. If credentials are missing, it safely falls back to `console` mode without failing API requests.
- **Testing push delivery:** Register a device via `POST /api/notifications/devices/`, trigger a test push via `POST /api/notifications/devices/test-push/`, and inspect logs at `GET /api/notifications/deliveries/`.

## Important Notes

- Never commit `.env`, service-account JSON files, or real database credentials.
- PostgreSQL is the sole database; Firebase is **not** used as a database.
