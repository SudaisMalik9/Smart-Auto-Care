import 'dart:convert';

import 'package:flutter/widgets.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

import 'push_notification_service.dart';

class ApiConfig {
  static const FlutterSecureStorage _storage = FlutterSecureStorage();
  static const String _storageKey = 'custom_api_base_url';
  static const String _manualOverrideKey = 'manual_api_url_override';

  // Configurable via --dart-define=API_BASE_URL=http://<host>:8000/api/
  // USB debugging default: adb reverse tcp:8000 tcp:8000
  static const String defaultBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8000/api/',
  );

  // Permanent public GitHub Gist auto-updated by Start_Smart_Auto_Care_Public.bat
  // so testers never have to paste a new temporary tunnel URL on each restart.
  static const String discoveryGistId = String.fromEnvironment(
    'LIVE_SERVER_GIST_ID',
    defaultValue: '19c44e2b1b25d051af1a83b0c62afbf4',
  );
  static const String discoveryGistOwner = 'SudaisMalik9';
  static const String discoveryGistFile = 'smart_auto_care_live_server.json';

  static String? _customBaseUrl;
  static String? _discoveredBaseUrl;
  static bool _isManualOverride = false;
  static DateTime? _lastDiscoveryAt;

  static String get baseUrl =>
      _customBaseUrl ?? _discoveredBaseUrl ?? defaultBaseUrl;

  static bool get isCustomBaseUrl => _customBaseUrl != null;

  static bool get isAutoSynced =>
      !_isManualOverride && _discoveredBaseUrl != null;

  static bool get _isTestBinding {
    try {
      return WidgetsBinding.instance.runtimeType.toString().contains('Test');
    } catch (_) {
      return false;
    }
  }

  /// Returns true when [url] points to an ephemeral quick-tunnel host
  /// (`.trycloudflare.com` or `.lhr.life`) whose subdomain rotates on restart.
  static bool isEphemeralTunnelUrl(String url) {
    final host = Uri.tryParse(url.trim())?.host.toLowerCase() ?? '';
    return host.endsWith('.trycloudflare.com') || host.endsWith('.lhr.life');
  }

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

  /// Parses either a GitHub Gist API payload or a raw JSON payload containing
  /// `{"api_url": "https://.../api/"}` and returns a normalized public API URL.
  /// Returns null for localhost placeholders or malformed payloads.
  static String? parseDiscoveredApiUrl(String responseBody) {
    try {
      final decoded = jsonDecode(responseBody);
      if (decoded is! Map<String, dynamic>) return null;

      Map<String, dynamic>? payload;
      final files = decoded['files'];
      if (files is Map) {
        final entry = files[discoveryGistFile];
        if (entry is Map && entry['content'] is String) {
          final inner = jsonDecode(entry['content'] as String);
          if (inner is Map<String, dynamic>) {
            payload = inner;
          }
        }
      } else {
        payload = decoded;
      }

      final rawUrl = payload?['api_url']?.toString().trim() ?? '';
      if (rawUrl.isEmpty) return null;

      final normalized = normalizeBaseUrl(rawUrl);
      final host = Uri.tryParse(normalized)?.host.toLowerCase() ?? '';
      if (host == 'localhost' || host == '127.0.0.1' || host == '0.0.0.0') {
        return null;
      }
      return normalized;
    } catch (_) {
      return null;
    }
  }

  /// Fetches the active public demo server URL published by
  /// `Start_Smart_Auto_Care_Public.bat` (GitHub Gist API first for zero cache
  /// delay, with raw Gist URL fallback).
  static Future<String?> refreshDiscoveredBaseUrl({bool force = false}) async {
    if (_isTestBinding || discoveryGistId.isEmpty) return null;
    if (!force && _isManualOverride) return null;

    final now = DateTime.now();
    if (!force &&
        _lastDiscoveryAt != null &&
        _discoveredBaseUrl != null &&
        now.difference(_lastDiscoveryAt!).inSeconds < 10) {
      return _discoveredBaseUrl;
    }

    final endpoints = <Uri>[
      Uri.parse('https://api.github.com/gists/$discoveryGistId'),
      Uri.parse(
        'https://gist.githubusercontent.com/$discoveryGistOwner/$discoveryGistId/raw/$discoveryGistFile',
      ),
    ];

    for (final endpoint in endpoints) {
      try {
        final response = await http
            .get(
              endpoint,
              headers: const {
                'Accept': 'application/vnd.github+json',
                'Cache-Control': 'no-cache',
              },
            )
            .timeout(const Duration(seconds: 4));

        if (response.statusCode == 200) {
          final discovered = parseDiscoveredApiUrl(response.body);
          if (discovered != null) {
            _discoveredBaseUrl = discovered;
            _lastDiscoveryAt = DateTime.now();
            if (force) {
              _customBaseUrl = null;
              _isManualOverride = false;
              try {
                await _storage.delete(key: _storageKey);
                await _storage.delete(key: _manualOverrideKey);
              } catch (_) {}
            }
            await PushNotificationService.syncNativeSession(baseUrl: baseUrl);
            return discovered;
          }
        }
      } catch (_) {
        // Try next discovery endpoint or fall back cleanly to defaultBaseUrl.
      }
    }

    return null;
  }

  /// Ensures auto-sync mode has the freshest live server URL before auth calls.
  static Future<void> ensureFreshBaseUrl() async {
    if (_isTestBinding || _isManualOverride) return;
    await refreshDiscoveredBaseUrl();
  }

  /// Loads any previously saved runtime Server URL override, or automatically
  /// discovers the live demo server URL when no permanent manual URL is pinned.
  static Future<void> loadSavedBaseUrl() async {
    String? saved;
    String? manualFlag;
    try {
      saved = await _storage.read(key: _storageKey);
      manualFlag = await _storage.read(key: _manualOverrideKey);
    } catch (_) {
      // Ignore storage errors in headless/test environments.
    }

    if (saved != null && saved.trim().isNotEmpty) {
      try {
        final normalized = normalizeBaseUrl(saved);
        final keepManual =
            manualFlag == 'true' || !isEphemeralTunnelUrl(normalized);
        if (keepManual) {
          _customBaseUrl = normalized;
          _isManualOverride = true;
          return;
        }
        // Previously saved ephemeral tunnel URL — prefer fresh auto-discovery
        // so upgrading the APK immediately connects without manual reset.
        _discoveredBaseUrl = normalized;
      } catch (_) {
        // Ignore invalid stored value.
      }
    }

    await refreshDiscoveredBaseUrl();
  }

  /// Validates, normalizes, and persists a new runtime Server URL.
  static Future<String> setBaseUrl(String raw) async {
    final normalized = normalizeBaseUrl(raw);
    _customBaseUrl = normalized;
    _isManualOverride = true;
    try {
      await _storage.write(key: _storageKey, value: normalized);
      await _storage.write(key: _manualOverrideKey, value: 'true');
    } catch (_) {
      // Allow in-memory override even if secure storage is unavailable in tests.
    }
    await PushNotificationService.syncNativeSession(baseUrl: normalized);
    return normalized;
  }

  /// Restores the compile-time default Server URL and clears manual override.
  static Future<void> resetBaseUrl() async {
    _customBaseUrl = null;
    _discoveredBaseUrl = null;
    _isManualOverride = false;
    _lastDiscoveryAt = null;
    try {
      await _storage.delete(key: _storageKey);
      await _storage.delete(key: _manualOverrideKey);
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
