import 'api_config.dart';
import 'api_service.dart';

class AssistanceService {
  static String get _base => ApiConfig.assistance;

  static List<Map<String, dynamic>> _asList(dynamic response) {
    dynamic data = response;

    if (data is Map && data['results'] is List) {
      data = data['results'];
    }

    if (data is! List) {
      throw Exception('The server returned an unexpected assistance list.');
    }

    return data.map((item) => Map<String, dynamic>.from(item as Map)).toList();
  }

  static Map<String, dynamic> _asMap(dynamic response) {
    if (response is! Map) {
      throw Exception('The server returned an unexpected assistance response.');
    }

    return Map<String, dynamic>.from(response);
  }

  // GET /api/assistance/categories/
  static Future<List<Map<String, dynamic>>> getCategories() async {
    final response = await ApiService.get('${_base}categories/');
    return _asList(response);
  }

  // GET /api/assistance/requests/
  static Future<List<Map<String, dynamic>>> getRequests() async {
    final response = await ApiService.get('${_base}requests/');
    return _asList(response);
  }

  // GET /api/assistance/requests/{requestId}/
  static Future<Map<String, dynamic>> getRequestDetails(int requestId) async {
    final response = await ApiService.get('${_base}requests/$requestId/');
    return _asMap(response);
  }

  // POST /api/assistance/requests/
  static Future<Map<String, dynamic>> createRequest({
    required int vehicleId,
    required int categoryId,
    required String description,
  }) async {
    final response = await ApiService.post('${_base}requests/', {
      'vehicle': vehicleId,
      'category': categoryId,
      'description': description,
    });
    return _asMap(response);
  }

  // GET /api/assistance/mechanics/available/?branch={branchId}
  static Future<List<Map<String, dynamic>>> getAvailableMechanics(
    int branchId,
  ) async {
    final uri = Uri.parse('${_base}mechanics/available/')
        .replace(queryParameters: {'branch': branchId.toString()});
    final response = await ApiService.get(uri.toString());
    return _asList(response);
  }

  // POST /api/assistance/requests/{requestId}/request-mechanic/
  static Future<Map<String, dynamic>> requestMechanic({
    required int requestId,
    required int branchId,
  }) async {
    final response = await ApiService.post(
      '${_base}requests/$requestId/request-mechanic/',
      {'branch': branchId},
    );
    return _asMap(response);
  }

  // POST /api/assistance/requests/{requestId}/accept/
  static Future<Map<String, dynamic>> acceptRequest(int requestId) async {
    final response = await ApiService.post(
      '${_base}requests/$requestId/accept/',
      {},
    );
    return _asMap(response);
  }

  // POST /api/assistance/requests/{requestId}/resolve/
  static Future<Map<String, dynamic>> resolveRequest(int requestId) async {
    final response = await ApiService.post(
      '${_base}requests/$requestId/resolve/',
      {},
    );
    return _asMap(response);
  }
}
