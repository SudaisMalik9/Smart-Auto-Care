import 'api_config.dart';
import 'api_service.dart';

class RepairService {
  static String get _base => '${ApiConfig.baseUrl}repairs/';

  static List<Map<String, dynamic>> _asList(dynamic response) {
    dynamic data = response;

    if (data is Map && data['results'] is List) {
      data = data['results'];
    }

    if (data is! List) {
      throw Exception('The server returned an unexpected repair jobs list.');
    }

    return data.map((item) => Map<String, dynamic>.from(item as Map)).toList();
  }

  static Map<String, dynamic> _asMap(dynamic response) {
    if (response is! Map) {
      throw Exception('The server returned an unexpected repair job response.');
    }

    return Map<String, dynamic>.from(response);
  }

  // GET /api/repairs/?branch=ID
  static Future<List<Map<String, dynamic>>> getRepairJobs({
    required int branchId,
    String? status,
  }) async {
    final query = <String, String>{'branch': branchId.toString()};

    if (status != null && status.isNotEmpty) {
      query['status'] = status;
    }

    final uri = Uri.parse(_base).replace(queryParameters: query);

    final response = await ApiService.get(uri.toString());

    return _asList(response);
  }

  // GET /api/repairs/{repairId}/
  static Future<Map<String, dynamic>> getRepairJobDetails(int repairId) async {
    final response = await ApiService.get('$_base$repairId/');

    return _asMap(response);
  }

  // POST /api/repairs/
  static Future<Map<String, dynamic>> createRepairJob({
    required int appointmentId,
    String customerConcern = '',
    String internalNotes = '',
    int? assignedMechanicId,
  }) async {
    final data = <String, dynamic>{
      'appointment_id': appointmentId,
      'customer_concern': customerConcern,
      'internal_notes': internalNotes,
      'assigned_mechanic': ?assignedMechanicId,
    };

    final response = await ApiService.post(_base, data);

    return _asMap(response);
  }

  // POST /api/repairs/{repairId}/status/
  static Future<Map<String, dynamic>> updateRepairStatus({
    required int repairId,
    required String status,
    String note = '',
  }) async {
    final response = await ApiService.post('$_base$repairId/status/', {
      'status': status,
      'note': note,
    });

    return _asMap(response);
  }
}
