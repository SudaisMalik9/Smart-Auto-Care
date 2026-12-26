# Smart Auto Care — Web QA Verification Report (Issue #56)

**QA Lead:** Mustafa Tahir (`mustafatahir113`)  
**Branch:** `feature/web` (synced with latest `origin/develop`)  

## 1. Automated Verification Checks
- **Web Portal (`web/`):**
  - `python manage.py check` — 0 issues
  - `python manage.py migrate` — Up to date
  - `python manage.py test website -v 1` — All tests passing (including Issue #56 QA regression suite)
- **Backend (`backend/`, read-only check):**
  - `python manage.py check` — 0 issues
  - `python manage.py makemigrations --check --dry-run` — No changes detected

## 2. Authentication, Role Isolation & Website QR Pairing
- [x] Single unified login (`/login/`) routes Admin, Workshop Owner, and Branch Manager according to credentials.
- [x] Unauthenticated requests to `/admin-dashboard/`, `/workshop-dashboard/`, and `/branch-manager-dashboard/` redirect cleanly to `/login/`.
- [x] Website QR Pairing (`/website-api/pairing/generate/` & `/exchange/`) generates live QR codes and enforces Workshop Owner role on exchange.

## 3. Workshop Onboarding, Branch Registration & Moderation
- [x] Workshop Owner can submit new branch applications (`POST /api/workshops/<id>/branch-applications/`) with `new`, `existing`, or `none` manager mode and optional PDF/JPG/PNG document.
- [x] Workshop Owner Dashboard displays live Branch Registration Applications (`PENDING`, `APPROVED`, `REJECTED` + `admin_note`).
- [x] Admin Dashboard renders live Branch Requests queue, inline/download Document Viewer, and Approve/Reject actions with required rejection note.

## 4. Branch Manager Invitations & Single-Branch Scoping
- [x] Workshop Owner sends Branch Manager email invitations (`POST /api/workshops/branches/<id>/manager-invitations/`).
- [x] Public invitation page (`/branch-manager-invite/<token>/`) supports new account registration and existing account sign-in/accept, followed by Admin approval.
- [x] Branch Manager Dashboard is scoped to the assigned branch only and blocks owner-only actions (such as registering new branches or editing the parent workshop profile).

## 5. Core Service Journey & Final Web QA Sign-Off
- [x] Repair Job completion (`POST /api/repairs/<id>/status/`) supports optional non-negative integer `mileage` (km) to update vehicle odometer and trigger maintenance reminders.
- [x] Strictly scoped to `web/` — zero modifications to `backend/` or `mobile_app/`.
- [x] Ready for review and merge into `develop` (not merged).
