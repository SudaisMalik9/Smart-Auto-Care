import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';

import 'auth_service.dart';

@pragma('vm:entry-point')
Future<void> firebaseMessagingBackgroundHandler(RemoteMessage message) async {
  try {
    if (Firebase.apps.isEmpty) {
      await Firebase.initializeApp();
    }
  } catch (_) {
    // Firebase may not be configured in non-Android / test builds.
  }
}

class PushNotificationService {
  static final GlobalKey<ScaffoldMessengerState> scaffoldMessengerKey =
      GlobalKey<ScaffoldMessengerState>();
  static bool _initialized = false;
  static bool _listenersRegistered = false;

  static String get currentPlatform {
    if (kIsWeb) return 'WEB';
    switch (defaultTargetPlatform) {
      case TargetPlatform.android:
        return 'ANDROID';
      case TargetPlatform.iOS:
        return 'IOS';
      default:
        return 'WEB';
    }
  }

  /// Initializes Firebase and attaches foreground/background listeners.
  /// Degrades safely when google-services.json is absent (e.g. CI/tests).
  static Future<bool> initialize() async {
    if (_initialized) return true;

    try {
      if (Firebase.apps.isEmpty) {
        await Firebase.initializeApp();
      }
      FirebaseMessaging.onBackgroundMessage(firebaseMessagingBackgroundHandler);

      if (!_listenersRegistered) {
        _listenersRegistered = true;
        FirebaseMessaging.onMessage.listen((RemoteMessage message) {
          final title = message.notification?.title?.trim() ?? '';
          final body = message.notification?.body?.trim() ?? '';
          final text = [
            if (title.isNotEmpty) title,
            if (body.isNotEmpty) body,
          ].join(' — ');
          if (text.isEmpty) return;

          final messenger = scaffoldMessengerKey.currentState;
          if (messenger != null) {
            messenger
              ..hideCurrentSnackBar()
              ..showSnackBar(
                SnackBar(
                  content: Text(text),
                  behavior: SnackBarBehavior.floating,
                  duration: const Duration(seconds: 5),
                ),
              );
          }
        });
        FirebaseMessaging.instance.onTokenRefresh.listen((newToken) {
          if (newToken.isNotEmpty) {
            AuthService.registerPushDevice(
              token: newToken,
              platform: currentPlatform,
            ).catchError((_) {});
          }
        });
      }

      _initialized = true;
      return true;
    } catch (error) {
      debugPrint('PushNotificationService: Firebase not initialized ($error)');
      return false;
    }
  }

  /// Requests Android 13+ / iOS notification permission, fetches the FCM token,
  /// and registers it with the Django backend (/api/notifications/devices/).
  static Future<String?> syncDeviceToken() async {
    final ready = await initialize();
    if (!ready) return null;

    try {
      final messaging = FirebaseMessaging.instance;
      await messaging.requestPermission(alert: true, badge: true, sound: true);

      final token = await messaging.getToken();
      if (token == null || token.isEmpty) return null;

      await AuthService.registerPushDevice(
        token: token,
        platform: currentPlatform,
      );
      return token;
    } catch (error) {
      debugPrint('PushNotificationService: Token sync skipped ($error)');
      return null;
    }
  }
}
