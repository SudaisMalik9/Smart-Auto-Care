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

  // GET /api/repairs/?branch=ID (branchId optional for customers/mechanics)
  static Future<List<Map<String, dynamic>>> getRepairJobs({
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
    int? mileage,
    int? serviceMileageKm,
    bool? oilChanged,
    String? oilType,
    int? nextServiceMileageKm,
    String? nextServiceDate,
  }) async {
    final effectiveMileage = serviceMileageKm ?? mileage;
    final payload = <String, dynamic>{
      'status': status,
      'note': note,
      'service_mileage_km': ?effectiveMileage,
      'mileage': ?effectiveMileage,
      'oil_changed': ?oilChanged,
      if (oilType != null && oilType.trim().isNotEmpty)
        'oil_type': oilType.trim(),
      'next_service_mileage_km': ?nextServiceMileageKm,
      if (nextServiceDate != null && nextServiceDate.trim().isNotEmpty)
        'next_service_date': nextServiceDate.trim(),
    };
    final response = await ApiService.post('$_base$repairId/status/', payload);

    return _asMap(response);
  }

  // GET /api/repairs/{repairId}/inspections/
  static Future<List<Map<String, dynamic>>> getInspections(int repairId) async {
    final response = await ApiService.get('$_base$repairId/inspections/');
    return _asList(response);
  }

  // POST /api/repairs/{repairId}/inspections/
  static Future<Map<String, dynamic>> createInspection({
    required int repairId,
    required String findings,
    String recommendedWork = '',
    num? estimatedCost,
  }) async {
    final data = <String, dynamic>{
      'findings': findings,
      'recommended_work': recommendedWork,
      'estimated_cost': ?estimatedCost,
    };
    final response = await ApiService.post(
      '$_base$repairId/inspections/',
      data,
    );
    return _asMap(response);
  }

  // GET /api/repairs/{repairId}/tasks/
  static Future<List<Map<String, dynamic>>> getTasks(int repairId) async {
    final response = await ApiService.get('$_base$repairId/tasks/');
    return _asList(response);
  }

  // POST /api/repairs/{repairId}/tasks/
  static Future<Map<String, dynamic>> createTask({
    required int repairId,
    required String title,
    String description = '',
    int? assignedMechanicId,
    int? estimatedMinutes,
  }) async {
    final data = <String, dynamic>{
      'title': title,
      'description': description,
      'assigned_mechanic': ?assignedMechanicId,
      'estimated_minutes': ?estimatedMinutes,
    };
    final response = await ApiService.post('$_base$repairId/tasks/', data);
    return _asMap(response);
  }

  // PATCH /api/repairs/{repairId}/tasks/{taskId}/
  static Future<Map<String, dynamic>> updateTask({
    required int repairId,
    required int taskId,
    required Map<String, dynamic> data,
  }) async {
    final response = await ApiService.patch(
      '$_base$repairId/tasks/$taskId/',
      data,
    );
    return _asMap(response);
  }

  // POST /api/repairs/{repairId}/approvals/{approvalId}/respond/
  static Future<Map<String, dynamic>> respondToApproval({
    required int repairId,
    required int approvalId,
    required String decision,
    String customerNote = '',
  }) async {
    final response = await ApiService.post(
      '$_base$repairId/approvals/$approvalId/respond/',
      {'decision': decision.toUpperCase(), 'customer_note': customerNote},
    );
    return _asMap(response);
  }
}
