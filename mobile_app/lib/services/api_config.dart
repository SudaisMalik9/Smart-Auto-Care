import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

import 'push_notification_service.dart';

class ApiConfig {
  static const FlutterSecureStorage _storage = FlutterSecureStorage();
  static const String _storageKey = 'custom_api_base_url';

  // Configurable via --dart-define=API_BASE_URL=http://<host>:8000/api/
  // USB debugging default: adb reverse tcp:8000 tcp:8000
  static const String defaultBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8000/api/',
  );

  static String? _customBaseUrl;

  static String get baseUrl => _customBaseUrl ?? defaultBaseUrl;

  static bool get isCustomBaseUrl => _customBaseUrl != null;

  /// Normalizes a pasted server URL so both:
  /// - `https://xyz.trycloudflare.com`
  /// - `https://xyz.trycloudflare.com/api/`
  /// resolve cleanly to `https://xyz.trycloudflare.com/api/`.
  static String normalizeBaseUrl(String raw) {
    final trimmed = raw.trim();
    if (trimmed.isEmpty) {
      throw const FormatException('Please enter a server URL.');
    }

    final lower = trimmed.toLowerCase();
    if (!lower.startsWith('http://') && !lower.startsWith('https://')) {
      throw const FormatException(
        'Server URL must start with http:// or https://.',
      );
    }

    final uri = Uri.tryParse(trimmed);
    if (uri == null || uri.host.isEmpty) {
      throw const FormatException('Please enter a valid server URL.');
    }

    var cleaned = trimmed.replaceAll(RegExp(r'/+$'), '');
    if (cleaned.toLowerCase().endsWith('/api')) {
      return '$cleaned/';
    }
    return '$cleaned/api/';
  }

  /// Loads any previously saved runtime Server URL override.
  static Future<void> loadSavedBaseUrl() async {
    try {
      final saved = await _storage.read(key: _storageKey);
      if (saved != null && saved.trim().isNotEmpty) {
        _customBaseUrl = normalizeBaseUrl(saved);
      }
    } catch (_) {
      // Ignore storage errors in headless/test environments.
    }
  }

  /// Validates, normalizes, and persists a new runtime Server URL.
  static Future<String> setBaseUrl(String raw) async {
    final normalized = normalizeBaseUrl(raw);
    _customBaseUrl = normalized;
    try {
      await _storage.write(key: _storageKey, value: normalized);
    } catch (_) {
      // Allow in-memory override even if secure storage is unavailable in tests.
    }
    await PushNotificationService.syncNativeSession(baseUrl: normalized);
    return normalized;
  }

  /// Restores the compile-time default Server URL.
  static Future<void> resetBaseUrl() async {
    _customBaseUrl = null;
    try {
      await _storage.delete(key: _storageKey);
    } catch (_) {
      // Ignore storage errors in headless/test environments.
    }
    await PushNotificationService.syncNativeSession(baseUrl: defaultBaseUrl);
  }

  /// Pings `${url}auth/profile/` to verify the backend is reachable.
  /// HTTP 200 or 401 confirms the Django API server responded.
  static Future<({bool ok, String message})> testConnection({
    String? candidateUrl,
  }) async {
    final String normalized;
    try {
      normalized = candidateUrl != null
          ? normalizeBaseUrl(candidateUrl)
          : baseUrl;
    } on FormatException catch (e) {
      return (ok: false, message: e.message);
    }

    try {
      final response = await http
          .get(
            Uri.parse('${normalized}auth/profile/'),
            headers: const {'Accept': 'application/json'},
          )
          .timeout(const Duration(seconds: 8));

      if (response.statusCode == 200 || response.statusCode == 401) {
        return (
          ok: true,
          message: 'Connected to backend (HTTP ${response.statusCode}).',
        );
      }

      return (
        ok: false,
        message: 'Server responded with HTTP ${response.statusCode}.',
      );
    } catch (error) {
      return (ok: false, message: 'Unable to reach server: $error');
    }
  }

  // Auth
  static String get register => '${baseUrl}auth/register/';
  static String get login => '${baseUrl}auth/login/';
  static String get logout => '${baseUrl}auth/logout/';
  static String get profile => '${baseUrl}auth/profile/';

  // Customers
  static String get customerProfile => '${baseUrl}customers/profile/';
  static String get customerVehicles => '${baseUrl}customers/vehicles/';
  static String get customerReminders => '${baseUrl}customers/reminders/';

  // Chat
  static String get chatConversations => '${baseUrl}chat/conversations/';

  // Public workshop discovery
  static String get publicWorkshops => '${baseUrl}workshops/public/';
  static String get customerWorkshopBranches =>
      '${baseUrl}workshops/public/branches/';

  // Branch manager portal & invitations
  static String get branchManagerBranch =>
      '${baseUrl}workshops/manager/branch/';
  static String get branchManagerInvitations =>
      '${baseUrl}workshops/manager-invitations/';

  // Appointments, repairs, billing, assistance, notifications
  static String get appointments => '${baseUrl}appointments/';
  static String get repairs => '${baseUrl}repairs/';
  static String get billingInvoices => '${baseUrl}billing/invoices/';
  static String get assistance => '${baseUrl}assistance/';
  static String get notifications => '${baseUrl}notifications/';
}
