# Smart Auto Care - API Contract



## 1. General Information



- Backend: Django

- API Framework: Django REST Framework

- Database: PostgreSQL

- Authentication: Token Authentication

- Base URL (local): http://127.0.0.1:8000

- API prefix: /api/



## 2. User Roles



The system supports four roles:



| Role | Code |

|---|---|

| Admin | ADMIN |

| Workshop Owner | WORKSHOP_OWNER |

| Customer | CUSTOMER |

| Mechanic | MECHANIC |



Public registration creates CUSTOMER accounts only.



Admin, Workshop Owner and Mechanic accounts must be created through authorized administrative processes.



## 3. Authentication



Protected endpoints require this HTTP header:



Authorization: Token YOUR_AUTH_TOKEN



Content-Type: application/json



### 3.1 Customer Registration



- Method: POST

- Endpoint: /api/auth/register/

- Authentication: Not required



Request:



{

  "username": "customer1",

  "email": "customer@example.com",

  "first_name": "Ali",

  "last_name": "Khan",

  "password": "StrongPassword!7391",

  "password_confirm": "StrongPassword!7391"

}



Success: HTTP 201



Response:



{

  "id": 1,

  "username": "customer1",

  "email": "customer@example.com",

  "first_name": "Ali",

  "last_name": "Khan"

}



Notes:

- Password confirmation must match.

- Password must satisfy Django password validation.

- Role is automatically assigned CUSTOMER.

- Clients cannot assign privileged roles through registration.




### 3.2 Login

- Method: POST
- Endpoint: /api/auth/login/
- Authentication: Not required
- Content-Type: application/json

Users can log in using either their username or email address.

**Option A — Username login**

Request:

{
  "username": "customer1",
  "password": "StrongPassword!7391"
}

**Option B — Email login**

Request:

{
  "email": "customer@example.com",
  "password": "StrongPassword!7391"
}

Important:
- Provide either username or email, not both.
- Email matching is case-insensitive.
- Invalid credentials return HTTP 400.
- Inactive accounts cannot log in.

Success: HTTP 200

Response:

{
  "message": "Login successful.",
  "token": "AUTH_TOKEN",
  "user": {
    "id": 1,
    "username": "customer1",
    "email": "customer@example.com",
    "first_name": "Ali",
    "last_name": "Khan",
    "role": "CUSTOMER"
  }
}

Error responses:
- HTTP 400: Missing login identifier, both identifiers supplied, invalid credentials or inactive account.



### 3.3 Logout



- Method: POST

- Endpoint: /api/auth/logout/

- Authentication: Required



Header:



Authorization: Token YOUR_AUTH_TOKEN



Success: HTTP 200



Response:



{

  "message": "Logout successful."

}



The user's authentication token is deleted.



### 3.4 User Profile



- Method: GET

- Endpoint: /api/auth/profile/

- Authentication: Required



Header:



Authorization: Token YOUR_AUTH_TOKEN



Success: HTTP 200



Response:



{

  "id": 1,

  "username": "customer1",

  "email": "customer@example.com",

  "first_name": "Ali",

  "last_name": "Khan",

  "role": "CUSTOMER"

}



Unauthenticated request: HTTP 401



## 4. Error Responses



Common validation errors:



- HTTP 400: Invalid input, duplicate username/email, password mismatch or invalid credentials.

- HTTP 401: Missing or invalid authentication token.

- HTTP 403: Authenticated user does not have permission for a restricted resource.



## 5. Frontend Integration Notes



Flutter and Website developers must:



1. Use the same backend API.

2. Send JSON requests.

3. Store the authentication token securely.

4. Include the Token authorization header for protected requests.

5. Read the role returned by login/profile.

6. Never assume a user's role from the frontend.

7. Handle API validation and authentication errors.



## 6. Implemented Backend Endpoints

### 6.1 Authentication & Website QR Pairing (`/api/auth/`)

- `POST /api/auth/register/` — Public customer registration (`CUSTOMER` role)
- `POST /api/auth/login/` — Login by `username` or `email` (rate-limited)
- `POST /api/auth/logout/` — Invalidate auth token
- `GET /api/auth/profile/` — Authenticated user profile
- `GET /api/auth/admin/users/?role=&is_active=&search=` — Admin platform user directory (`ADMIN` only)
- `POST /api/auth/website-pairing/generate/` — Generate logged-out website QR code (5-minute expiry, SHA-256 hashed)
- `POST /api/auth/website-pairing/scan/` — Authenticated Workshop Owner scans QR code
- `POST /api/auth/website-pairing/approve/` — Explicit Workshop Owner approve/reject
- `POST /api/auth/website-pairing/exchange/` — Website polls/exchanges approved code for token

### 6.2 Customer Profile & Vehicles (`/api/customers/`)

- `GET, PATCH /api/customers/profile/`
- `GET, POST /api/customers/vehicles/`
- `GET, PATCH /api/customers/vehicles/<id>/`
- `DELETE /api/customers/vehicles/<id>/delete/`

### 6.3 Public Workshop Discovery & Available Slots (`/api/workshops/public/`)

Accessible to any authenticated user (including `CUSTOMER`):

- `GET /api/workshops/public/?city=&service=&search=` — Active workshops with active branches, operating hours, service count, and minimum price
- `GET /api/workshops/public/<id>/` — Workshop detail with active branches, departments, services, and operating hours
- `GET /api/workshops/public/branches/?workshop=&city=&service=&search=` — Searchable active branches
- `GET /api/workshops/public/branches/<branch_id>/services/?department=&search=` — Active services and pricing for a branch
- `GET /api/workshops/public/branches/<branch_id>/available-slots/?date=YYYY-MM-DD&service=<id>` — Available booking slots computed from branch operating hours, mechanic capacity, and existing active bookings

### 6.4 Workshop Applications & Management (`/api/workshops/`)

- `GET, POST /api/workshops/applications/` — Customer Workshop Owner application (PDF/JPG/PNG document validated by magic bytes)
- `GET /api/workshops/admin/applications/?status=` — Admin application queue
- `PATCH /api/workshops/admin/applications/<id>/review/` — Admin approve/reject
- `GET /api/workshops/admin/applications/<id>/document/` — Admin authenticated document download
- `GET /api/workshops/admin/moderation/workshops/` — Admin workshop moderation list (auto-expires timed suspensions)
- `POST /api/workshops/admin/moderation/workshops/<workshop_id>/suspend/` — Admin suspend workshop (`indefinite: true` OR timed `duration` + `unit`)
- `POST /api/workshops/admin/moderation/workshops/<workshop_id>/reactivate/` — Admin lift workshop suspension
- `GET /api/workshops/admin/moderation/workshops/<workshop_id>/history/` — Admin moderation audit log
- `GET /api/workshops/owner/suspension-status/` — Workshop Owner active suspension & latest re-approval status
- `GET, POST /api/workshops/owner/reapproval-requests/` — Suspended Workshop Owner submits/views re-approval appeal
- `GET /api/workshops/admin/moderation/reapproval-requests/?status=` — Admin re-approval request queue
- `PATCH /api/workshops/admin/moderation/reapproval-requests/<id>/review/` — Admin approve (auto-reactivates workshop) or reject re-approval request
- `GET, POST /api/workshops/`, `GET, PUT, PATCH, DELETE /api/workshops/<id>/`
- `GET, POST /api/workshops/<workshop_id>/branches/`, `GET, PUT, PATCH, DELETE /api/workshops/branches/<id>/`
- `GET, POST /api/workshops/branches/<branch_id>/operating-hours/`, `GET, PUT, PATCH, DELETE /api/workshops/operating-hours/<id>/`
- `GET, POST /api/workshops/branches/<branch_id>/departments/`, `GET, PUT, PATCH, DELETE /api/workshops/departments/<id>/`
- `GET, POST /api/workshops/branches/<branch_id>/services/`, `GET, PUT, PATCH, DELETE /api/workshops/services/<id>/`

### 6.5 Staff & Mechanics (`/api/staff/`)

- `GET, POST /api/staff/`, `GET, PATCH /api/staff/<staff_id>/`, `POST /api/staff/<staff_id>/deactivate/`
- `GET, POST /api/staff/invitations/`, `POST /api/staff/invitations/accept/`, `POST /api/staff/invitations/register/`, `POST /api/staff/invitations/<id>/revoke/`
- `GET, PATCH /api/staff/mechanic-profile/`, `GET /api/staff/skills/`
- `GET, POST /api/staff/<staff_id>/working-hours/`, `GET, PATCH, DELETE /api/staff/<staff_id>/working-hours/<hours_id>/`

### 6.6 Appointments, Repairs, Billing, Chat & Roadside Assistance

- **Appointments (`/api/appointments/`):** `GET, POST /`, `GET /<id>/`, `POST /<id>/confirm/`, `POST /<id>/reject/`, `POST /<id>/cancel/`, `GET, POST /<id>/alternatives/`, `POST /<id>/alternatives/<alt_id>/respond/`, `POST /<id>/assign-mechanic/`, `POST /<id>/start/`, `POST /<id>/complete/`
- **Repairs (`/api/repairs/`):** `GET, POST /`, `GET /<id>/`, `POST /<id>/status/`, `GET, POST /<id>/inspections/`, `GET, POST /<id>/tasks/`, `PATCH /<id>/tasks/<task_id>/`, `POST /<id>/approvals/<approval_id>/respond/`
- **Billing (`/api/billing/`):** `GET, POST /invoices/`, `GET /invoices/<id>/`, `GET, PATCH /invoices/<id>/bill-image/`, `GET, POST /invoices/<id>/payments/`
- **Chat (`/api/chat/`):** `GET, POST /conversations/`, `GET, POST /conversations/<id>/messages/`
- **Roadside Assistance (`/api/assistance/`):** `GET /categories/`, `GET, POST /requests/`, `GET /requests/<id>/`, `GET /mechanics/available/?branch=`, `POST /requests/<id>/request-mechanic/`, `POST /requests/<id>/accept/`, `POST /requests/<id>/resolve/`

### 6.7 In-App & Push Notifications (`/api/notifications/`)

- `GET /api/notifications/` — List user notifications
- `GET, DELETE /api/notifications/<id>/`
- `GET /api/notifications/unread-count/`
- `PATCH /api/notifications/<id>/read/`, `PATCH /api/notifications/read-all/`
- `GET, POST, DELETE /api/notifications/devices/` — List, register, or deactivate device push tokens (`ANDROID`, `IOS`, `WEB`)
- `POST /api/notifications/devices/test-push/` — Send a test push notification to the authenticated user's active devices
- `POST /api/notifications/test-email/` — Send a test email notification via configured SMTP/Gmail backend
- `GET /api/notifications/deliveries/` — View push delivery audit logs (`SENT`, `FAILED`, `SKIPPED`)
