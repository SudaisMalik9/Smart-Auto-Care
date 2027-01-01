# Contributing to Smart Auto Care

Thank you for contributing to Smart Auto Care!

## Team Rules

1. Never push directly to `develop` or `main`.
2. Work on your assigned feature, fix, or docs branch (`feature/backend`, `feature/flutter`, `feature/web`, `bugfix/...`, `docs/...`).
3. Keep commits focused with clear, descriptive commit messages (e.g., `feat(...)`, `fix(...)`, `perf(...)`, `docs(...)`).
4. Run relevant automated tests and linters before opening a Pull Request.
5. Open a Pull Request targeting `develop` and link related GitHub issues.
6. Wait for CI checks and Project Lead review/approval before merging.

## Branching Model

- `develop` — **Default & active integration branch** (tracks all ongoing team progress and GitHub Insights).
- `main` — **Release branch** updated via Pull Request from `develop` after full end-to-end QA verification.
- Feature branches:
  - `feature/backend` — Backend Lead (Sudais Malik)
  - `feature/flutter` — Flutter Mobile Developer (Shaheer Faisal)
  - `feature/web` — Web Portal Developer (Mustafa Tahir)
  - `bugfix/<short-name>` / `docs/<short-name>` — Targeted fixes or documentation updates

## Development Workflow

1. Sync with `origin/develop` (`git fetch origin && git pull origin develop`).
2. Create or switch to your feature/fix branch.
3. Implement your changes cleanly within your module scope.
4. Run local verification:
   - **Backend:** `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py test --verbosity 1`
   - **Flutter:** `dart format --output=none --set-exit-if-changed .`, `flutter analyze`, `flutter test`
5. Commit and push your branch to `origin`.
6. Open a Pull Request targeting `develop`.

## Automated CI Checks (GitHub Actions)

Two workflows run automatically on Pull Requests and pushes to `develop`, `main`, and feature branches:

1. **Smart Auto Care Backend CI (`.github/workflows/backend-ci.yml`):**
   - Spins up PostgreSQL 16 and Python 3.13.
   - Installs `backend/requirements.txt`.
   - Runs `python -m compileall -q .`, `python manage.py check`, `python manage.py makemigrations --check --dry-run`, and the full Django backend test suite (`python manage.py test --verbosity 2`).
2. **Smart Auto Care CI (`.github/workflows/flutter-ci.yml`):**
   - Verifies repository structure (`README.md`, `CONTRIBUTING.md`, `mobile_app/`, `backend/`, `web/`, `database/`, `docs/`).
   - Runs `flutter pub get`, `dart format --output=none --set-exit-if-changed .`, `flutter analyze`, and `flutter test` in `mobile_app/`.
   - Verifies Python syntax across `backend/`.

## Code Quality & Security

- Follow PEP 8 / Django best practices for Python and Dart/Flutter formatting guidelines for mobile code.
- **Never commit secrets:** `.env`, `google-services.json`, Firebase service-account JSON keys, API tokens, or database dumps must stay outside version control.
- Update `docs/api-contract.md` whenever backend request/response contracts change.
- Coordinate cross-layer changes via GitHub Issues so backend, mobile, and web stay aligned.
