import 'api_config.dart';
import 'api_service.dart';

class StaffService {
  static String get _base => '${ApiConfig.baseUrl}staff/';

  static List<Map<String, dynamic>> _asList(dynamic response) {
    dynamic data = response;

    if (data is Map && data['results'] is List) {
      data = data['results'];
    }

    if (data is! List) {
      throw Exception('The server returned an unexpected staff list.');
    }

    return data.map((item) => Map<String, dynamic>.from(item as Map)).toList();
  }

  static Map<String, dynamic> _asMap(dynamic response) {
    if (response is! Map) {
      throw Exception('The server returned an unexpected response.');
    }

    return Map<String, dynamic>.from(response);
  }

  // ------------------------------------------------------------
  // BRANCH STAFF
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>> getStaff(int branchId) async {
    final response = await ApiService.get('$_base?branch=$branchId');

    return _asList(response);
  }

  static Future<Map<String, dynamic>> getStaffDetails(int staffId) async {
    final response = await ApiService.get('$_base$staffId/');

    return _asMap(response);
  }

  static Future<Map<String, dynamic>> updateStaff(
    int staffId,
    Map<String, dynamic> data,
  ) async {
    final response = await ApiService.patch('$_base$staffId/', data);

    return _asMap(response);
  }

  static Future<void> deactivateStaff(int staffId) async {
    await ApiService.post('$_base$staffId/deactivate/', {});
  }

  // ------------------------------------------------------------
  // MECHANIC INVITATIONS
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>> getInvitations(int branchId) async {
    final response = await ApiService.get(
      '${_base}invitations/?branch=$branchId',
    );

    return _asList(response);
  }

  static Future<Map<String, dynamic>> inviteMechanic({
    required int branchId,
    required String email,
  }) async {
    final response = await ApiService.post('${_base}invitations/', {
      'branch_id': branchId,
      'email': email.trim(),
    });

    return _asMap(response);
  }

  static Future<void> revokeInvitation(int invitationId) async {
    await ApiService.post('${_base}invitations/$invitationId/revoke/', {});
  }
}
