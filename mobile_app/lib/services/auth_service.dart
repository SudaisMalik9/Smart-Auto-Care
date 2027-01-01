import 'dart:async';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import 'api_config.dart';
import 'api_service.dart';
import 'notification_service.dart';
import 'push_notification_service.dart';

class AuthService {
  static const FlutterSecureStorage _storage = FlutterSecureStorage();

  static const String _tokenKey = 'auth_token';
  static const String _pushTokenKey = 'fcm_device_token';
  static const String _pushPlatformKey = 'fcm_device_platform';

  // Login using email or username.
  static Future<Map<String, dynamic>> login({
    required String identifier,
    required String password,
  }) async {
    await ApiConfig.ensureFreshBaseUrl();
    final input = identifier.trim();

    final Map<String, dynamic> data = {
      if (input.contains('@')) 'email': input else 'username': input,
      'password': password,
    };

    final response = await ApiService.post(ApiConfig.login, data);

    final token = response['token'];

    if (token is! String || token.isEmpty) {
      throw Exception('Login response did not contain a valid token.');
    }

    await _storage.write(key: _tokenKey, value: token);

    ApiService.authToken = token;

    await PushNotificationService.syncNativeSession(
      baseUrl: ApiConfig.baseUrl,
      authToken: token,
    );

    // Fire-and-forget FCM registration so login never blocks on Firebase.
    unawaited(
      PushNotificationService.syncDeviceToken().catchError((_) => null),
    );

    return Map<String, dynamic>.from(response['user']);
  }

  // Register a new CUSTOMER account.
  static Future<Map<String, dynamic>> register({
    required String username,
    required String email,
    required String firstName,
    required String lastName,
    required String password,
    required String passwordConfirm,
  }) async {
    await ApiConfig.ensureFreshBaseUrl();
    final response = await ApiService.post(ApiConfig.register, {
      'username': username,
      'email': email,
      'first_name': firstName,
      'last_name': lastName,
      'password': password,
      'password_confirm': passwordConfirm,
    });

    return Map<String, dynamic>.from(response);
  }

  // Step 1: Request a 6-digit password reset OTP via email.
  static Future<Map<String, dynamic>> requestPasswordResetOtp(
    String email,
  ) async {
    await ApiConfig.ensureFreshBaseUrl();
    final response = await ApiService.post(
      '${ApiConfig.baseUrl}auth/password-reset/request-otp/',
      {'email': email.trim()},
    );
    return Map<String, dynamic>.from(response as Map);
  }

  // Step 2: Verify the 6-digit OTP and receive a single-use reset_token.
  static Future<Map<String, dynamic>> verifyPasswordResetOtp({
    required String email,
    required String otp,
  }) async {
    await ApiConfig.ensureFreshBaseUrl();
    final response = await ApiService.post(
      '${ApiConfig.baseUrl}auth/password-reset/verify-otp/',
      {'email': email.trim(), 'otp': otp.trim()},
    );
    return Map<String, dynamic>.from(response as Map);
  }

  // Step 3: Confirm the new password using the verified reset_token.
  static Future<Map<String, dynamic>> confirmPasswordReset({
    required String email,
    required String resetToken,
    required String newPassword,
    required String newPasswordConfirm,
  }) async {
    await ApiConfig.ensureFreshBaseUrl();
    final response = await ApiService.post(
      '${ApiConfig.baseUrl}auth/password-reset/confirm/',
      {
        'email': email.trim(),
        'reset_token': resetToken,
        'new_password': newPassword,
        'new_password_confirm': newPasswordConfirm,
      },
    );
    return Map<String, dynamic>.from(response as Map);
  }

  // Restore an existing login session.
  static Future<Map<String, dynamic>?> restoreSession() async {
    final token = await _storage.read(key: _tokenKey);

    if (token == null || token.isEmpty) {
      return null;
    }

    ApiService.authToken = token;

    await PushNotificationService.syncNativeSession(
      baseUrl: ApiConfig.baseUrl,
      authToken: token,
    );

    final response = await ApiService.get(ApiConfig.profile);

    unawaited(
      PushNotificationService.syncDeviceToken().catchError((_) => null),
    );

    return Map<String, dynamic>.from(response);
  }

  // Get the currently authenticated user's profile without blocking on FCM sync.
  static Future<Map<String, dynamic>> getProfile() async {
    final response = await ApiService.get(ApiConfig.profile);

    return Map<String, dynamic>.from(response);
  }

  // Update the customer's phone number.
  static Future<void> updateCustomerPhone(String phone) async {
    await ApiService.patch(ApiConfig.customerProfile, {'phone': phone});
  }

  // Save and register a push device token for the active authenticated user.
  static Future<void> registerPushDevice({
    required String token,
    required String platform,
  }) async {
    final normalizedPlatform = platform.toUpperCase();
    await _storage.write(key: _pushTokenKey, value: token);
    await _storage.write(key: _pushPlatformKey, value: normalizedPlatform);

    if (ApiService.authToken != null) {
      await NotificationService.registerDeviceToken(
        token: token,
        platform: normalizedPlatform,
      );
    }
  }

  // Build the POST /api/auth/logout/ payload, including device_token when available.
  static Map<String, dynamic> buildLogoutPayload({String? deviceToken}) {
    final trimmed = deviceToken?.trim();
    if (trimmed != null && trimmed.isNotEmpty) {
      return {'device_token': trimmed};
    }
    return <String, dynamic>{};
  }

  // Logout, deactivate any registered push token, and clear local auth token.
  static Future<void> logout() async {
    try {
      if (ApiService.authToken != null) {
        String? pushToken = await _storage.read(key: _pushTokenKey);
        if (pushToken == null || pushToken.trim().isEmpty) {
          pushToken = await PushNotificationService.getCurrentToken();
        }
        final pushPlatform = await _storage.read(key: _pushPlatformKey);
        if (pushToken != null &&
            pushToken.isNotEmpty &&
            pushPlatform != null &&
            pushPlatform.isNotEmpty) {
          try {
            await NotificationService.deactivateDeviceToken(
              token: pushToken,
              platform: pushPlatform,
            );
          } catch (_) {
            // Do not block logout if push deactivation fails.
          }
        }
        try {
          await ApiService.post(
            ApiConfig.logout,
            buildLogoutPayload(deviceToken: pushToken),
          );
        } catch (_) {
          // Always complete local logout even if network or token already failed.
        }
      }
    } finally {
      await _storage.delete(key: _tokenKey);
      await _storage.delete(key: _pushTokenKey);
      await _storage.delete(key: _pushPlatformKey);
      ApiService.authToken = null;
      await PushNotificationService.clearNativeSession();
    }
  }
}
