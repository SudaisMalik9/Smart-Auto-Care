import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../screens/chat_conversation_screen.dart';
import '../screens/invoices_screen.dart';
import '../screens/maintenance_reminders_screen.dart';
import '../screens/notifications_screen.dart';
import '../screens/roadside_assistance_screen.dart';
import 'api_config.dart';
import 'api_service.dart';
import 'auth_service.dart';
import 'notification_service.dart';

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
  static final GlobalKey<NavigatorState> navigatorKey =
      GlobalKey<NavigatorState>();

  static const MethodChannel _nativeChannel = MethodChannel(
    'smart_auto_care/notifications',
  );

  static bool _initialized = false;
  static bool _listenersRegistered = false;
  static bool _nativeHandlerAttached = false;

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

  /// Syncs the active API base URL and auth token into native Android storage
  /// so inline Reply and Mark as Read actions work even when
  /// the Flutter app is closed or backgrounded.
  static Future<void> syncNativeSession({
    String? baseUrl,
    String? authToken,
  }) async {
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) return;
    if (WidgetsBinding.instance.runtimeType.toString().contains('Test')) return;
    try {
      await _nativeChannel
          .invokeMethod('syncSession', {
            'baseUrl': baseUrl ?? ApiConfig.baseUrl,
            'authToken': authToken ?? ApiService.authToken ?? '',
          })
          .timeout(const Duration(seconds: 1));
    } catch (_) {
      // Safe no-op in tests or unsupported platforms.
    }
  }

  /// Clears stored native Android auth token on logout.
  static Future<void> clearNativeSession() async {
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) return;
    if (WidgetsBinding.instance.runtimeType.toString().contains('Test')) return;
    try {
      await _nativeChannel
          .invokeMethod('clearSession')
          .timeout(const Duration(seconds: 1));
    } catch (_) {
      // Safe no-op in tests or unsupported platforms.
    }
  }

  /// Parses high-signal fields from either a data-only Android push or
  /// a standard notification-block push.
  static Map<String, dynamic> parseNotificationPayload(
    Map<String, dynamic> data, {
    String? fallbackTitle,
    String? fallbackBody,
  }) {
    final title = (data['title']?.toString().trim().isNotEmpty ?? false)
        ? data['title'].toString().trim()
        : (fallbackTitle?.trim() ?? '');
    final body = (data['body']?.toString().trim().isNotEmpty ?? false)
        ? data['body'].toString().trim()
        : (fallbackBody?.trim() ?? '');
    final notificationId =
        int.tryParse(data['notification_id']?.toString() ?? '') ?? 0;
    final conversationId =
        int.tryParse(data['conversation_id']?.toString() ?? '') ?? 0;
    final category = (data['category'] ?? data['notification_type'] ?? 'SYSTEM')
        .toString()
        .trim()
        .toUpperCase();
    final relatedUrl = (data['related_url'] ?? '').toString().trim();
    final canReply =
        data['can_reply']?.toString().toLowerCase() == 'true' &&
        conversationId > 0;

    return {
      'notification_id': notificationId,
      'conversation_id': conversationId,
      'category': category,
      'related_url': relatedUrl,
      'title': title,
      'body': body,
      'can_reply': canReply,
    };
  }

  static String formatBannerText(Map<String, dynamic> payload) {
    final title = (payload['title'] ?? '').toString().trim();
    final body = (payload['body'] ?? '').toString().trim();
    if (title.isEmpty) return body;
    if (body.isEmpty) return title;
    return '$title: $body';
  }

  static void attachNativeTapHandler() {
    if (_nativeHandlerAttached ||
        kIsWeb ||
        defaultTargetPlatform != TargetPlatform.android) {
      return;
    }
    _nativeHandlerAttached = true;
    _nativeChannel.setMethodCallHandler((call) async {
      if (call.method == 'onNotificationTap' && call.arguments is Map) {
        final raw = Map<String, dynamic>.from(call.arguments as Map);
        handleNotificationTap(parseNotificationPayload(raw));
      }
    });
  }

  /// Checks if the app was cold-started by tapping a native Android notification.
  static Future<void> checkPendingTapAction() async {
    attachNativeTapHandler();
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) return;
    if (WidgetsBinding.instance.runtimeType.toString().contains('Test')) return;
    try {
      final result = await _nativeChannel
          .invokeMethod('getInitialNotificationAction')
          .timeout(const Duration(seconds: 1));
      if (result is Map) {
        final raw = Map<String, dynamic>.from(result);
        handleNotificationTap(parseNotificationPayload(raw));
      }
    } catch (_) {
      // Safe no-op in tests or unsupported platforms.
    }
  }

  /// Routes a tapped notification directly to the matching screen and marks it read.
  static void handleNotificationTap(Map<String, dynamic> payload) {
    final notificationId = payload['notification_id'] is int
        ? payload['notification_id'] as int
        : int.tryParse(payload['notification_id']?.toString() ?? '') ?? 0;
    final conversationId = payload['conversation_id'] is int
        ? payload['conversation_id'] as int
        : int.tryParse(payload['conversation_id']?.toString() ?? '') ?? 0;
    final category = (payload['category'] ?? '').toString().toUpperCase();
    final title = (payload['title'] ?? 'Chat').toString().trim();

    if (notificationId > 0 && ApiService.authToken != null) {
      NotificationService.markAsRead(notificationId)
          .catchError((_) => <String, dynamic>{});
    }

    final navigator = navigatorKey.currentState;
    if (navigator == null) return;

    if (conversationId > 0) {
      navigator.push(
        MaterialPageRoute(
          builder: (_) => ChatConversationScreen(
            conversationId: conversationId,
            title: title.isNotEmpty ? title : 'Conversation #$conversationId',
          ),
        ),
      );
      return;
    }

    switch (category) {
      case 'MAINTENANCE_REMINDER':
        navigator.push(
          MaterialPageRoute(builder: (_) => const MaintenanceRemindersScreen()),
        );
        return;
      case 'INVOICE':
      case 'PAYMENT':
        navigator.push(
          MaterialPageRoute(builder: (_) => const InvoicesScreen()),
        );
        return;
      case 'ASSISTANCE':
        navigator.push(
          MaterialPageRoute(builder: (_) => const RoadsideAssistanceScreen()),
        );
        return;
      default:
        navigator.push(
          MaterialPageRoute(builder: (_) => const NotificationsScreen()),
        );
    }
  }

  /// Displays a sleek foreground interactive banner with Reply (for chat) or
  /// Mark Read (for all other alerts).
  static void showForegroundBanner(Map<String, dynamic> payload) {
    final text = formatBannerText(payload);
    if (text.isEmpty) return;

    final messenger = scaffoldMessengerKey.currentState;
    if (messenger == null) return;

    final canReply = payload['can_reply'] == true;
    final notificationId = payload['notification_id'] is int
        ? payload['notification_id'] as int
        : 0;

    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          content: Text(text, maxLines: 2, overflow: TextOverflow.ellipsis),
          behavior: SnackBarBehavior.floating,
          duration: const Duration(seconds: 5),
          action: SnackBarAction(
            label: canReply
                ? 'Reply'
                : (notificationId > 0 ? 'Mark read' : 'Open'),
            onPressed: () {
              if (canReply) {
                handleNotificationTap(payload);
              } else if (notificationId > 0) {
                NotificationService.markAsRead(notificationId)
                    .catchError((_) => <String, dynamic>{});
              } else {
                handleNotificationTap(payload);
              }
            },
          ),
        ),
      );
  }

  /// Initializes Firebase and attaches foreground/background listeners.
  /// Degrades safely when google-services.json is absent (e.g. CI/tests).
  static Future<bool> initialize() async {
    attachNativeTapHandler();
    if (_initialized) return true;

    try {
      if (Firebase.apps.isEmpty) {
        await Firebase.initializeApp();
      }
      FirebaseMessaging.onBackgroundMessage(firebaseMessagingBackgroundHandler);

      if (!_listenersRegistered) {
        _listenersRegistered = true;
        FirebaseMessaging.onMessage.listen((RemoteMessage message) {
          final payload = parseNotificationPayload(
            message.data,
            fallbackTitle: message.notification?.title,
            fallbackBody: message.notification?.body,
          );
          showForegroundBanner(payload);
        });
        FirebaseMessaging.onMessageOpenedApp.listen((RemoteMessage message) {
          final payload = parseNotificationPayload(
            message.data,
            fallbackTitle: message.notification?.title,
            fallbackBody: message.notification?.body,
          );
          handleNotificationTap(payload);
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

  /// Returns the current FCM registration token if Firebase is initialized,
  /// or null safely in tests / non-Firebase builds.
  static Future<String?> getCurrentToken() async {
    if (!_initialized && Firebase.apps.isEmpty) return null;
    try {
      final token = await FirebaseMessaging.instance.getToken();
      if (token == null || token.trim().isEmpty) return null;
      return token.trim();
    } catch (_) {
      return null;
    }
  }

  /// Requests Android 13+ / iOS notification permission, fetches the FCM token,
  /// and registers it with the Django backend (/api/notifications/devices/).
  static Future<String?> syncDeviceToken() async {
    await syncNativeSession();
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
