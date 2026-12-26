import 'api_config.dart';
import 'api_service.dart';

class BranchManagerService {
  static Map<String, dynamic> _asMap(dynamic response) {
    if (response is! Map) {
      throw Exception(
        'The server returned an unexpected branch manager response.',
      );
    }
    return Map<String, dynamic>.from(response);
  }

  /// Extracts the invitation UUID token from either:
  /// - `smartautocare://branch-manager-invite?token=<uuid>`
  /// - `/branch-manager-invite?token=<uuid>`
  /// - or a raw token string.
  static String? extractInviteToken(String rawInput) {
    final trimmed = rawInput.trim();
    if (trimmed.isEmpty) return null;

    final uri = Uri.tryParse(trimmed);
    if (uri != null && uri.queryParameters.containsKey('token')) {
      final token = uri.queryParameters['token']?.trim();
      return (token != null && token.isNotEmpty) ? token : null;
    }

    if (!trimmed.contains('://') && !trimmed.contains('/')) {
      return trimmed;
    }
    return null;
  }

  // GET /api/workshops/manager/branch/
  static Future<Map<String, dynamic>> getAssignedBranch() async {
    final response = await ApiService.get(ApiConfig.branchManagerBranch);
    return _asMap(response);
  }

  // GET /api/workshops/manager-invitations/verify/?token=<uuid>
  static Future<Map<String, dynamic>> verifyInvitation(String token) async {
    final uri = Uri.parse('${ApiConfig.branchManagerInvitations}verify/')
        .replace(queryParameters: {'token': token.trim()});
    final response = await ApiService.get(uri.toString());
    return _asMap(response);
  }

  // POST /api/workshops/manager-invitations/accept/
  static Future<Map<String, dynamic>> acceptInvitation(String token) async {
    final response = await ApiService.post(
      '${ApiConfig.branchManagerInvitations}accept/',
      {'token': token.trim()},
    );
    return _asMap(response);
  }

  // POST /api/workshops/manager-invitations/register/
  static Future<Map<String, dynamic>> registerWithInvitation({
    required String token,
    required String email,
    required String username,
    required String firstName,
    required String lastName,
    String phone = '',
    required String password,
    required String passwordConfirm,
  }) async {
    final response = await ApiService.post(
      '${ApiConfig.branchManagerInvitations}register/',
      {
        'token': token.trim(),
        'email': email.trim(),
        'username': username.trim(),
        'first_name': firstName.trim(),
        'last_name': lastName.trim(),
        'phone': phone.trim(),
        'password': password,
        'password_confirm': passwordConfirm,
      },
    );
    return _asMap(response);
  }
}
