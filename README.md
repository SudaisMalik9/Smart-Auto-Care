# Smart Auto Care

**Smart Vehicle Repair & Maintenance Management System**

## About the Project

Smart Auto Care is a vehicle maintenance and repair management system connecting vehicle owners, workshops, and drivers through one platform.

The system consists of a Flutter mobile application and a Python-based web application and backend.

## Main User Roles

- **Vehicle Owner:** Manage vehicles, view service history, book workshops, and receive maintenance reminders.
- **Workshop:** Manage service requests, repair jobs, and invoices.
- **Driver:** Handle assigned vehicle tasks and update vehicle or job status.
- **Administrator:** Manage users, workshops, and platform operations.

## Planned Features

- Vehicle profile management
- Digital service history
- Maintenance reminders
- Workshop discovery and booking
- Repair and job status tracking
- Invoice and bill management
- Mileage and GPS-based updates
- Workshop management dashboard
- Administrative dashboard

## Technology Stack

| Component | Technology |
|---|---|
| Mobile Application | Flutter and Dart |
| Web Application | Python and Django |
| Backend API | Django REST Framework |
| Database | PostgreSQL (planned) |
| Version Control | Git and GitHub |
| CI/CD | GitHub Actions |

Firebase is not part of the planned architecture.

## Download Android Test APK

- **Direct Download (ARM64 Android, Firebase FCM Push + Inline Reply & Mark as Read enabled):** [SmartAutoCare-Android-arm64.apk](https://github.com/SudaisMalik9/Smart-Auto-Care/raw/develop/releases/SmartAutoCare-Android-arm64.apk) (`releases/SmartAutoCare-Android-arm64.apk`)

### Tester Quick-Start Guide (No USB Cable / Works on Any 4G/5G or Wi-Fi)

1. Download and install `SmartAutoCare-Android-arm64.apk` on your Android phone (allow **Install unknown apps** when prompted).
2. Ask the host to double-click `Start_Smart_Auto_Care_Public.bat` on their laptop and share the printed `https://<id>.trycloudflare.com/api/` URL.
3. Open **Smart Auto Care** → tap the ⚙️ **Server URL** icon button on the Welcome or Login screen → paste the URL → tap **Save** (you can also tap **Test Connection** first).
4. Sign up or log in and test live over any mobile data or Wi-Fi connection.

## Repository Structure

- `mobile_app/` - Flutter mobile application
- `backend/` - Django backend and REST API
- `web/` - Workshop and admin website
- `database/` - Database documentation and migrations
- `docs/` - Project documentation

## Team

- **Sudais Malik** - Project Lead
- **Shaheer Faisal** - Developer
- **Mustafa Tahir** - Developer

## Development Status

Repository foundation and project development are in progress.

## Contribution

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before contributing.

All code contributions should be submitted through Pull Requests.
Direct pushes to the main branch are not part of the team workflow.
