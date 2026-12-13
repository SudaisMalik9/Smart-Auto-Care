import 'api_config.dart';
import 'api_service.dart';

class AppointmentService {
  static String get _base => '${ApiConfig.baseUrl}appointments/';

  static List<Map<String, dynamic>> _asList(dynamic response) {
    dynamic data = response;

    if (data is Map && data['results'] is List) {
      data = data['results'];
    }

    if (data is! List) {
      throw Exception('The server returned an unexpected appointment list.');
    }

    return data.map((item) => Map<String, dynamic>.from(item as Map)).toList();
  }

  static Map<String, dynamic> _asMap(dynamic response) {
    if (response is! Map) {
      throw Exception(
        'The server returned an unexpected appointment response.',
      );
    }

    return Map<String, dynamic>.from(response);
  }

  // GET BOOKINGS
  static Future<List<Map<String, dynamic>>> getAppointments({
    int? branchId,
    String? status,
  }) async {
    final query = <String, String>{};

    if (branchId != null) {
      query['branch'] = branchId.toString();
    }

    if (status != null && status.isNotEmpty) {
      query['status'] = status;
    }

    final uri = Uri.parse(_base)
        .replace(queryParameters: query.isEmpty ? null : query);

    final response = await ApiService.get(uri.toString());
    return _asList(response);
  }

  // GET BOOKING DETAILS
  static Future<Map<String, dynamic>> getAppointmentDetails(
    int appointmentId,
  ) async {
    final response = await ApiService.get('$_base$appointmentId/');
    return _asMap(response);
  }

  // CREATE BOOKING (CUSTOMER)
  static Future<Map<String, dynamic>> createAppointment({
    required int branchId,
    required int vehicleId,
    required int serviceId,
    required String preferredDatetime,
    String customerNotes = '',
  }) async {
    final response = await ApiService.post(_base, {
      'branch': branchId,
      'vehicle': vehicleId,
      'service': serviceId,
      'preferred_datetime': preferredDatetime,
      'customer_notes': customerNotes,
    });

    return _asMap(response);
  }

  // RESPOND TO ALTERNATIVE DATE (CUSTOMER)
  static Future<Map<String, dynamic>> respondToAlternative(
    int appointmentId,
    int alternativeId, {
    required String decision,
    String note = '',
  }) async {
    final response = await ApiService.post(
      '$_base$appointmentId/alternatives/$alternativeId/respond/',
      {'decision': decision, 'note': note},
    );

    return _asMap(response);
  }

  // CONFIRM BOOKING
  static Future<Map<String, dynamic>> confirmAppointment(
    int appointmentId, {
    required String scheduledDatetime,
  }) async {
    final response = await ApiService.post('$_base$appointmentId/confirm/', {
      'scheduled_datetime': scheduledDatetime,
    });

    return _asMap(response);
  }

  // REJECT BOOKING
  static Future<Map<String, dynamic>> rejectAppointment(
    int appointmentId, {
    required String reason,
  }) async {
    final response = await ApiService.post('$_base$appointmentId/reject/', {
      'reason': reason,
    });

    return _asMap(response);
  }

  // CANCEL BOOKING
  static Future<Map<String, dynamic>> cancelAppointment(
    int appointmentId, {
    String reason = '',
  }) async {
    final response = await ApiService.post('$_base$appointmentId/cancel/', {
      'reason': reason,
    });

    return _asMap(response);
  }

  // PROPOSE ALTERNATIVE DATE
  static Future<Map<String, dynamic>> proposeAlternative(
    int appointmentId, {
    required String proposedDatetime,
  }) async {
    final response = await ApiService.post(
      '$_base$appointmentId/alternatives/',
      {'proposed_datetime': proposedDatetime},
    );

    return _asMap(response);
  }

  // ASSIGN MECHANIC
  static Future<Map<String, dynamic>> assignMechanic(
    int appointmentId, {
    required int mechanicId,
  }) async {
    final response = await ApiService.post(
      '$_base$appointmentId/assign-mechanic/',
      {'mechanic_id': mechanicId},
    );

    return _asMap(response);
  }

  // START APPOINTMENT
  static Future<Map<String, dynamic>> startAppointment(
    int appointmentId,
  ) async {
    final response = await ApiService.post('$_base$appointmentId/start/', {});

    return _asMap(response);
  }

  // COMPLETE APPOINTMENT
  static Future<Map<String, dynamic>> completeAppointment(
    int appointmentId,
  ) async {
    final response = await ApiService.post(
      '$_base$appointmentId/complete/',
      {},
    );

    return _asMap(response);
  }
}
