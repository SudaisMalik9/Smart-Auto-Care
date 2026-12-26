class ApiConfig {
  // Configurable via --dart-define=API_BASE_URL=http://<host>:8000/api/
  // USB debugging default: adb reverse tcp:8000 tcp:8000
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8000/api/',
  );

  static const String register = '${baseUrl}auth/register/';
  static const String login = '${baseUrl}auth/login/';
  static const String logout = '${baseUrl}auth/logout/';
  static const String profile = '${baseUrl}auth/profile/';

  static const String customerProfile = '${baseUrl}customers/profile/';
  static const String customerVehicles = '${baseUrl}customers/vehicles/';
  static const String customerReminders = '${baseUrl}customers/reminders/';
  // Chat
  static const String chatConversations = '${baseUrl}chat/conversations/';

  // Public workshop discovery
  static const String publicWorkshops = '${baseUrl}workshops/public/';
  static const String customerWorkshopBranches =
      '${baseUrl}workshops/public/branches/';

  // Branch manager portal & invitations
  static const String branchManagerBranch =
      '${baseUrl}workshops/manager/branch/';
  static const String branchManagerInvitations =
      '${baseUrl}workshops/manager-invitations/';

  // Appointments, repairs, billing, assistance, notifications
  static const String appointments = '${baseUrl}appointments/';
  static const String repairs = '${baseUrl}repairs/';
  static const String billingInvoices = '${baseUrl}billing/invoices/';
  static const String assistance = '${baseUrl}assistance/';
  static const String notifications = '${baseUrl}notifications/';
}
