# Smart Auto Care - API Contract



## 1. General Information



- Backend: Django

- API Framework: Django REST Framework

- Database: PostgreSQL

- Authentication: Token Authentication

- Base URL (local): http://127.0.0.1:8000

- API prefix: /api/



## 2. User Roles



The system supports five roles:



| Role | Code |

|---|---|

| Admin | ADMIN |

| Workshop Owner | WORKSHOP_OWNER |

| Branch Manager | BRANCH_MANAGER |

| Customer | CUSTOMER |

| Mechanic | MECHANIC |



Public registration creates CUSTOMER accounts only.



Admin, Workshop Owner, Branch Manager, and Mechanic accounts must be created or approved through authorized administrative/invitation workflows.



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
- `GET /api/auth/profile/` — Authenticated user profile (includes read-only `branch_id`, `assigned_branch`, `approval_status`, `is_approved` metadata for `BRANCH_MANAGER` accounts)
- `GET /api/auth/admin/users/?role=&is_active=&search=` — Admin platform user directory (`ADMIN` only)
- `POST /api/auth/website-pairing/generate/` — Generate logged-out website QR code (5-minute expiry, SHA-256 hashed)
- `POST /api/auth/website-pairing/scan/` — Authenticated Workshop Owner scans QR code
- `POST /api/auth/website-pairing/approve/` — Explicit Workshop Owner approve/reject
- `POST /api/auth/website-pairing/exchange/` — Website polls/exchanges approved code for token

### 6.2 Customer Profile, Vehicles & Maintenance Reminders (`/api/customers/`)

- `GET, PATCH /api/customers/profile/`
- `GET, POST /api/customers/vehicles/` — Supports `vehicle_type` (`CAR`, `SUV`, `TRUCK`, `VAN`, `MOTORCYCLE`, `OTHER`) and `current_mileage`
- `GET, PATCH /api/customers/vehicles/<id>/` — Updating `current_mileage` automatically evaluates active maintenance reminders and dispatches deduplicated `MAINTENANCE_REMINDER` notifications when thresholds are reached
- `DELETE /api/customers/vehicles/<id>/delete/`
- `GET, POST /api/customers/reminders/?vehicle=&status=` — List/create mileage-based (`interval_km` / `due_mileage` / `warning_threshold_km`) or date-based (`due_date`) maintenance reminders
- `GET, PATCH, DELETE /api/customers/reminders/<id>/` — Inspect, update/dismiss, or delete a maintenance reminder
- `POST /api/customers/reminders/<id>/complete/` — Mark reminder completed (optional `completed_mileage` updates vehicle odometer if higher; `auto_schedule_next: true` schedules the next interval automatically)
- `POST /api/customers/reminders/check/` — Evaluate active reminders across all customer vehicles (or a specific `vehicle`) and trigger due/overdue notifications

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
- **Branch Manager Portal & Invitations:**
  - `GET /api/workshops/manager/branch/` — Approved `BRANCH_MANAGER` retrieves their assigned active branch (`404` if unapproved/unassigned)
  - `GET, POST /api/workshops/branches/<branch_id>/manager-invitations/` — `WORKSHOP_OWNER` lists or sends a Branch Manager email invitation (returns `token` / `acceptance_token`)
  - `POST /api/workshops/manager-invitations/<invitation_id>/revoke/` — `WORKSHOP_OWNER` revokes a pending invitation
  - `GET /api/workshops/manager-invitations/verify/?token=<uuid>` — Public token verification (auto-expires stale invites; returns `account_exists` flag and invitation metadata)
  - `POST /api/workshops/manager-invitations/accept/` — Authenticated existing user accepts invitation matching their email (`status` → `PENDING_ADMIN_APPROVAL`)
  - `POST /api/workshops/manager-invitations/register/` — Public registration for invited new manager (`409 Conflict` if email already exists; creates unapproved `BRANCH_MANAGER` → `PENDING_ADMIN_APPROVAL`)
  - `GET /api/workshops/admin/manager-invitations/?status=ALL` — `ADMIN` lists Branch Manager approval requests (defaults to `PENDING_ADMIN_APPROVAL`)
  - `PATCH /api/workshops/admin/manager-invitations/<id>/review/` — `ADMIN` approves (assigns `branch.manager` + active `BRANCH_ADMIN` staff record, promotes role, notifies Owner & Manager) or rejects (requires `admin_note`)
- **Branch Registration Applications:**
  - `GET, POST /api/workshops/branch-applications/` and `GET, POST /api/workshops/<workshop_id>/branch-applications/` — `WORKSHOP_OWNER` submits multipart branch registration with optional PDF/JPG/PNG verification document (`branch_document`) and manager assignment (`manager_mode`: `new`, `existing`, or `none`)
  - `GET /api/workshops/admin/branch-applications/?status=` — `ADMIN` lists branch registration applications
  - `PATCH /api/workshops/admin/branch-applications/<id>/review/` — `ADMIN` approves (creates branch and optional `BRANCH_MANAGER` account/assignment) or rejects (requires `admin_note`)
  - `GET /api/workshops/admin/branch-applications/<id>/document/` — `ADMIN` downloads uploaded branch verification document
- **Branch Manager Scoping:** Approved `BRANCH_MANAGER` accounts can manage operating hours, departments, services, staff/mechanic invitations, appointments, repairs, invoices, chat conversations, and roadside assistance strictly for their assigned branch, while owner-only actions (workshop CRUD, branch creation/deletion/editing, moderation/re-approval, Branch Manager invitations, and branch registration applications) remain restricted to `WORKSHOP_OWNER`.

### 6.5 Staff & Mechanics (`/api/staff/`)

- `GET, POST /api/staff/`, `GET, PATCH /api/staff/<staff_id>/`, `POST /api/staff/<staff_id>/deactivate/`
- `GET, POST /api/staff/invitations/`, `POST /api/staff/invitations/accept/`, `POST /api/staff/invitations/register/`, `POST /api/staff/invitations/<id>/revoke/`
- `GET, PATCH /api/staff/mechanic-profile/`, `GET /api/staff/skills/`
- `GET, POST /api/staff/<staff_id>/working-hours/`, `GET, PATCH, DELETE /api/staff/<staff_id>/working-hours/<hours_id>/`

### 6.6 Appointments, Repairs, Billing, Chat & Roadside Assistance

- **Appointments (`/api/appointments/`):** `GET, POST /`, `GET /<id>/`, `POST /<id>/confirm/`, `POST /<id>/reject/`, `POST /<id>/cancel/`, `GET, POST /<id>/alternatives/`, `POST /<id>/alternatives/<alt_id>/respond/`, `POST /<id>/assign-mechanic/`, `POST /<id>/start/`, `POST /<id>/complete/`
- **Repairs (`/api/repairs/`):** `GET, POST /`, `GET /<id>/`, `POST /<id>/status/` (accepts optional `mileage` on `COMPLETED` to update vehicle odometer and auto-evaluate maintenance reminders), `GET, POST /<id>/inspections/`, `GET, POST /<id>/tasks/`, `PATCH /<id>/tasks/<task_id>/`, `POST /<id>/approvals/<approval_id>/respond/`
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
- **Interactive Push Payloads (Android FCM HTTP v1):** Android devices receive high-priority data-only payloads with condensed `title`/`body`, `category`, `channel_id` (`smart_auto_care_chat`, `smart_auto_care_alerts`, `smart_auto_care_default`), `conversation_id`, `can_reply` (`true` for chat messages enabling inline notification reply), and `can_mark_read` (`true` for all notifications). iOS and Web devices receive standard `notification` blocks alongside the structured `data` payload.
