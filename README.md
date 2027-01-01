# Smart Auto Care

**Smart Vehicle Repair & Maintenance Management System**

[![Backend CI](https://github.com/SudaisMalik9/Smart-Auto-Care/actions/workflows/backend-ci.yml/badge.svg?branch=develop)](https://github.com/SudaisMalik9/Smart-Auto-Care/actions/workflows/backend-ci.yml)
[![Smart Auto Care CI](https://github.com/SudaisMalik9/Smart-Auto-Care/actions/workflows/flutter-ci.yml/badge.svg?branch=develop)](https://github.com/SudaisMalik9/Smart-Auto-Care/actions/workflows/flutter-ci.yml)

---

## About the Project

Smart Auto Care is a full-stack vehicle maintenance and workshop management platform connecting **Customers (Vehicle Owners)**, **Workshop Owners**, **Branch Managers**, **Mechanics**, and **Platform Administrators** across three connected interfaces:

1. **Backend REST API (`backend/`)** — Django + Django REST Framework + PostgreSQL.
2. **Mobile Application (`mobile_app/`)** — Flutter Android app for Customers, Mechanics, Branch Managers, and Workshop Owners.
3. **Web Portal (`web/`)** — Django web portal for Workshop Owners, Branch Managers, and Platform Administrators (with QR pairing login).

---

## User Roles

| Role | Core Capabilities |
|---|---|
| **Customer (Vehicle Owner)** | Register/manage multiple vehicles, log manual service mileage & oil-change records, receive maintenance reminders, discover workshops, book appointments, approve repair estimates, track repair status, view invoices, chat with workshops, request roadside assistance, and submit verified 1–5 star reviews. |
| **Workshop Owner** | Submit workshop applications (with business documents), manage branches/departments/services/operating hours, invite Branch Managers & Mechanics, manage bookings & repair jobs, generate itemized invoices, respond to chat/reviews, and submit suspension re-approval requests. |
| **Branch Manager** | Manage assigned branch bookings, repair jobs, staff, services, customer chat, and branch-level notifications. |
| **Mechanic** | View assigned repair jobs and branch roadside assistance requests, submit inspections/estimates, update repair tasks/status, and record post-service mileage & oil-change details. |
| **Administrator** | Approve/reject Workshop Owner, Branch, and Branch Manager applications, suspend/reactivate workshops, review re-approval requests, monitor platform operations, and moderate reviews. |

---

## Implemented Platform Capabilities

### Backend API (`backend/` — Complete, `308 / 308` Automated Tests Passing)
- **Authentication & RBAC:** Token authentication, strict role-based permissions, device-token deactivation on logout, and web QR pairing.
- **Secure Email OTP Password Reset:** Cryptographically secure 6-digit email OTP (`request-otp`, `verify-otp`, `confirm`) with salted HMAC-SHA256 hashing, 10-minute expiry, 60-second anti-enumeration cooldown, attempt lockout, rate limiting, and auth token revocation.
- **Vehicle & Manual Maintenance Management:** Multi-vehicle profiles, manual service mileage & oil-change records (`VehicleServiceRecord` — no physical odometer/GPS hardware required) accessible to owners and authorized servicing staff/mechanics, plus maintenance reminders.
- **Workshop Onboarding & Governance:** Document-verified Workshop Owner applications (PDF/JPG/PNG, magic-byte validated, private media protected with `403`), multi-branch approvals, suspension & re-approval lifecycle, Branch Manager & Mechanic invitations.
- **Public Discovery & Appointment Booking:** Workshop/branch discovery with available time slots, ratings summary, past-date rejection, branch operating-hours validation, confirm/reject/reschedule/cancel workflows, and status history.
- **Repair Lifecycle & Itemized Billing:** Inspections, cost estimates, customer approvals, repair tasks, completion sync to linked appointments, and itemized invoices with payment recording.
- **Communication & Assistance:** Customer–workshop chat threads and role-scoped roadside assistance workflows.
- **Verified Workshop Ratings & Reviews:** 1–5 star reviews restricted to eligible completed services, cross-record duplicate prevention across linked appointments and repair jobs, exact branch validation, live `average_rating` / `review_count`, and Admin moderation.
- **Asynchronous Notifications & Email Policy:** Off-request background delivery via `ThreadPoolExecutor` + `transaction.on_commit(...)` for Firebase Cloud Messaging (FCM HTTP v1 with cached OAuth2 tokens & stale-token deactivation) and Gmail SMTP. Policy-controlled emails send on key business events while suppressing email noise for individual chat messages and intermediate updates.

---

## Current Project Status

| Component | Branch | Status |
|---|---|---|
| **Backend API (`backend/`)** | `develop` | **Completed & Merged** (`308 / 308` Django tests passing, PostgreSQL migrations synced, full API contract documented in [docs/api-contract.md](docs/api-contract.md)) |
| **Flutter Mobile App (`mobile_app/`)** | `feature/flutter` | **Final QA & Integration Sprint** (tracked in issues `#65`–`#68`) |
| **Web Portal (`web/`)** | `feature/web` | **Final QA & Integration Sprint** (tracked in issues `#69`–`#71`, `#56`) |
| **Release Branch (`main`)** | `main` | Reserved for final end-to-end verified FYP release merge (`develop` -> `main`) |

---

## Technology Stack

| Component | Technology |
|---|---|
| **Mobile Application** | Flutter & Dart (Android ARM64) |
| **Web Portal** | Python & Django |
| **Backend API** | Python 3.13, Django 6.1, Django REST Framework 3.18 |
| **Database** | PostgreSQL (sole primary database via Psycopg 3) |
| **Push Notifications** | Firebase Cloud Messaging (FCM HTTP v1 — push delivery only) |
| **Email Delivery** | Gmail SMTP (async background delivery) |
| **CI/CD** | GitHub Actions (`backend-ci.yml` with PostgreSQL 16, `flutter-ci.yml`) |

---

## Download Android Test APK

- **Direct Download (ARM64 Android, FCM Push + Inline Reply & Mark as Read enabled):** [SmartAutoCare-Android-arm64.apk](https://github.com/SudaisMalik9/Smart-Auto-Care/raw/develop/releases/SmartAutoCare-Android-arm64.apk) (`releases/SmartAutoCare-Android-arm64.apk`)

### Tester Quick-Start Guide (No USB Cable / Works on Any 4G/5G or Wi-Fi)

1. Download and install `SmartAutoCare-Android-arm64.apk` on your Android phone (allow **Install unknown apps** when prompted).
2. Ask the host to run `Start_Smart_Auto_Care_Public.bat` on their laptop and share the live tunnel URL (`https://<tunnel-host>/api/`).
3. Open **Smart Auto Care** -> tap the **Server URL** settings icon on the Welcome/Login screen -> paste the URL -> tap **Test Connection** -> **Save**.
4. Sign up or log in and test live over any mobile data or Wi-Fi network.

---

## Repository Structure

```text
Smart-Auto-Care/
├── backend/         # Django + DRF REST API, PostgreSQL models, migrations & 308 tests
├── mobile_app/      # Flutter cross-platform mobile application
├── web/             # Workshop Owner, Branch Manager & Admin web portal
├── docs/            # Full API contract (docs/api-contract.md)
├── releases/        # Distributable Android ARM64 test APK
├── database/        # Database migration & backup placeholders
├── scripts/         # Helper launch & environment scripts
└── .github/         # CI workflows & PR template
```

### Key Documentation
- **Backend Setup, Notifications & Testing:** [backend/README.md](backend/README.md)
- **Complete REST API Contract (including OTP, Service Records & Reviews):** [docs/api-contract.md](docs/api-contract.md)
- **Contributing & Git Workflow:** [CONTRIBUTING.md](CONTRIBUTING.md)

---

## Team

| Member | GitHub | Role |
|---|---|---|
| **Sudais Malik** | [@SudaisMalik9](https://github.com/SudaisMalik9) | Project Lead & Backend Lead (`feature/backend`) |
| **Shaheer Faisal** | [@shaheerfaisal6-ship-it](https://github.com/shaheerfaisal6-ship-it) | Flutter Mobile Developer (`feature/flutter`) |
| **Mustafa Tahir** | [@mustafatahir113](https://github.com/mustafatahir113) | Web Portal Developer & QA (`feature/web`) |

---

## Contribution & Branching Policy

- `develop` is the active integration and default branch (GitHub Insights tracks ongoing team contributions on `develop`).
- `main` is reserved for verified release milestones.
- All changes must be submitted via Pull Requests from feature/fix/docs branches — never push directly to `develop` or `main`.
- Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a Pull Request.
