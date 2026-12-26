import 'api_config.dart';
import 'api_service.dart';

class MaintenanceReminderService {
  static String get _base => ApiConfig.customerReminders;

  static List<Map<String, dynamic>> _asList(dynamic response) {
    dynamic data = response;

    if (data is Map && data['results'] is List) {
      data = data['results'];
    } else if (data is Map && data['reminders'] is List) {
      data = data['reminders'];
    }

    if (data is! List) {
      throw Exception('The server returned an unexpected reminders list.');
    }

    return data.map((item) => Map<String, dynamic>.from(item as Map)).toList();
  }

  static Map<String, dynamic> _asMap(dynamic response) {
    if (response is! Map) {
      throw Exception('The server returned an unexpected reminder response.');
    }

    return Map<String, dynamic>.from(response);
  }

  // GET /api/customers/reminders/?vehicle=&status=
  static Future<List<Map<String, dynamic>>> getReminders({
    int? vehicleId,
    String? status,
  }) async {
    final query = <String, String>{};
    if (vehicleId != null) {
      query['vehicle'] = vehicleId.toString();
    }
    if (status != null && status.isNotEmpty) {
      query['status'] = status.toUpperCase();
    }

    final uri = Uri.parse(_base)
        .replace(queryParameters: query.isEmpty ? null : query);
    final response = await ApiService.get(uri.toString());
    return _asList(response);
  }

  // POST /api/customers/reminders/
  static Future<Map<String, dynamic>> createReminder({
    required int vehicleId,
    required String title,
    String description = '',
    int? intervalKm,
    int? dueMileage,
    int? warningThresholdKm,
    String? dueDate,
  }) async {
    final payload = <String, dynamic>{
      'vehicle': vehicleId,
      'title': title,
      'description': description,
      'interval_km': ?intervalKm,
      'due_mileage': ?dueMileage,
      'warning_threshold_km': ?warningThresholdKm,
      'due_date': ?dueDate,
    };

    final response = await ApiService.post(_base, payload);
    return _asMap(response);
  }

  // PATCH /api/customers/reminders/{id}/
  static Future<Map<String, dynamic>> updateReminder(
    int reminderId,
    Map<String, dynamic> data,
  ) async {
    final response = await ApiService.patch('$_base$reminderId/', data);
    return _asMap(response);
  }

  // PATCH /api/customers/reminders/{id}/ (DISMISSED)
  static Future<Map<String, dynamic>> dismissReminder(int reminderId) async {
    return updateReminder(reminderId, {'status': 'DISMISSED'});
  }

  // DELETE /api/customers/reminders/{id}/
  static Future<void> deleteReminder(int reminderId) async {
    await ApiService.delete('$_base$reminderId/');
  }

  // POST /api/customers/reminders/{id}/complete/
  static Future<Map<String, dynamic>> completeReminder(
    int reminderId, {
    int? completedMileage,
    bool autoScheduleNext = true,
  }) async {
    final payload = <String, dynamic>{
      'completed_mileage': ?completedMileage,
      'auto_schedule_next': autoScheduleNext,
    };
    final response = await ApiService.post(
      '$_base$reminderId/complete/',
      payload,
    );
    return _asMap(response);
  }

  // POST /api/customers/reminders/check/
  static Future<Map<String, dynamic>> checkReminders() async {
    final response = await ApiService.post('${_base}check/', {});
    return _asMap(response);
  }
}
