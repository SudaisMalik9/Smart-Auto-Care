import 'api_config.dart';
import 'api_service.dart';

class NotificationService {
  static String get _base => ApiConfig.notifications;

  static List<Map<String, dynamic>> _asList(dynamic response) {
    dynamic data = response;

    if (data is Map && data['results'] is List) {
      data = data['results'];
    }

    if (data is! List) {
      throw Exception('The server returned an unexpected notifications list.');
    }

    return data.map((item) => Map<String, dynamic>.from(item as Map)).toList();
  }

  static Map<String, dynamic> _asMap(dynamic response) {
    if (response is! Map) {
      throw Exception(
        'The server returned an unexpected notification response.',
      );
    }

    return Map<String, dynamic>.from(response);
  }

  // GET /api/notifications/
  static Future<List<Map<String, dynamic>>> getNotifications() async {
    final response = await ApiService.get(_base);
    return _asList(response);
  }

  // GET /api/notifications/unread-count/
  static Future<int> getUnreadCount() async {
    final response = await ApiService.get('${_base}unread-count/');
    final map = _asMap(response);
    return int.tryParse(map['unread_count']?.toString() ?? '0') ?? 0;
  }

  // PATCH /api/notifications/{id}/read/
  static Future<Map<String, dynamic>> markAsRead(int notificationId) async {
    final response = await ApiService.patch('$_base$notificationId/read/', {});
    return _asMap(response);
  }

  // PATCH /api/notifications/read-all/
  static Future<Map<String, dynamic>> markAllAsRead() async {
    final response = await ApiService.patch('${_base}read-all/', {});
    return _asMap(response);
  }

  // DELETE /api/notifications/{id}/
  static Future<void> deleteNotification(int notificationId) async {
    await ApiService.delete('$_base$notificationId/');
  }

  // GET /api/notifications/devices/
  static Future<List<Map<String, dynamic>>> getRegisteredDevices() async {
    final response = await ApiService.get('${_base}devices/');
    return _asList(response);
  }

  // POST /api/notifications/devices/
  static Future<Map<String, dynamic>> registerDeviceToken({
    required String token,
    required String platform,
  }) async {
    final response = await ApiService.post('${_base}devices/', {
      'token': token,
      'platform': platform.toUpperCase(),
    });
    return _asMap(response);
  }

  // DELETE /api/notifications/devices/
  static Future<void> deactivateDeviceToken({
    required String token,
    required String platform,
  }) async {
    await ApiService.delete(
      '${_base}devices/',
      data: {'token': token, 'platform': platform.toUpperCase()},
    );
  }

  // POST /api/notifications/devices/test-push/
  static Future<Map<String, dynamic>> sendTestPush() async {
    final response = await ApiService.post('${_base}devices/test-push/', {});
    return _asMap(response);
  }

  // GET /api/notifications/deliveries/
  static Future<List<Map<String, dynamic>>> getPushDeliveries() async {
    final response = await ApiService.get('${_base}deliveries/');
    return _asList(response);
  }
}
