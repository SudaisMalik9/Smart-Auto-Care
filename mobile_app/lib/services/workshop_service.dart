import 'api_config.dart';
import 'api_service.dart';

class WorkshopService {
  static String get _base => '${ApiConfig.baseUrl}workshops/';

  // Convert either a normal list or a paginated DRF response into a list.
  static List<Map<String, dynamic>> _asList(dynamic response) {
    dynamic data = response;

    if (data is Map && data['results'] is List) {
      data = data['results'];
    }

    if (data is! List) {
      throw Exception('The server returned an unexpected list response.');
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
  // WORKSHOPS
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>> getWorkshops() async {
    final response = await ApiService.get(_base);
    return _asList(response);
  }

  static Future<Map<String, dynamic>> createWorkshop({
    required String name,
    String description = '',
    String email = '',
    String phone = '',
  }) async {
    final response = await ApiService.post(_base, {
      'name': name,
      'description': description,
      'email': email,
      'phone': phone,
    });

    return _asMap(response);
  }

  static Future<Map<String, dynamic>> updateWorkshop(
    int workshopId,
    Map<String, dynamic> data,
  ) async {
    final response = await ApiService.patch('$_base$workshopId/', data);

    return _asMap(response);
  }

  static Future<void> deleteWorkshop(int workshopId) async {
    await ApiService.delete('$_base$workshopId/');
  }

  // ------------------------------------------------------------
  // BRANCHES
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>> getBranches(int workshopId) async {
    final response = await ApiService.get('$_base$workshopId/branches/');

    return _asList(response);
  }

  static Future<Map<String, dynamic>> createBranch(
    int workshopId, {
    required String name,
    required String address,
    required String city,
    String phone = '',
    String email = '',
    bool isPrimary = false,
  }) async {
    final response = await ApiService.post('$_base$workshopId/branches/', {
      'name': name,
      'address': address,
      'city': city,
      'phone': phone,
      'email': email,
      'is_primary': isPrimary,
    });

    return _asMap(response);
  }

  static Future<Map<String, dynamic>> updateBranch(
    int branchId,
    Map<String, dynamic> data,
  ) async {
    final response = await ApiService.patch(
      '${_base}branches/$branchId/',
      data,
    );

    return _asMap(response);
  }

  static Future<void> deleteBranch(int branchId) async {
    await ApiService.delete('${_base}branches/$branchId/');
  }

  // ------------------------------------------------------------
  // OPERATING HOURS
  // weekday: 0 = Monday, 6 = Sunday
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>> getOperatingHours(
    int branchId,
  ) async {
    final response = await ApiService.get(
      '${_base}branches/$branchId/operating-hours/',
    );

    return _asList(response);
  }

  static Future<Map<String, dynamic>> createOperatingHours(
    int branchId, {
    required int weekday,
    required bool isClosed,
    String? openingTime,
    String? closingTime,
  }) async {
    final response = await ApiService.post(
      '${_base}branches/$branchId/operating-hours/',
      {
        'weekday': weekday,
        'is_closed': isClosed,
        'opening_time': isClosed ? null : openingTime,
        'closing_time': isClosed ? null : closingTime,
      },
    );

    return _asMap(response);
  }

  static Future<Map<String, dynamic>> updateOperatingHours(
    int hoursId,
    Map<String, dynamic> data,
  ) async {
    final response = await ApiService.patch(
      '${_base}operating-hours/$hoursId/',
      data,
    );

    return _asMap(response);
  }

  static Future<void> deleteOperatingHours(int hoursId) async {
    await ApiService.delete('${_base}operating-hours/$hoursId/');
  }

  // ------------------------------------------------------------
  // DEPARTMENTS
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>> getDepartments(int branchId) async {
    final response = await ApiService.get(
      '${_base}branches/$branchId/departments/',
    );

    return _asList(response);
  }

  static Future<Map<String, dynamic>> createDepartment(
    int branchId, {
    required String name,
    String description = '',
  }) async {
    final response = await ApiService.post(
      '${_base}branches/$branchId/departments/',
      {'name': name, 'description': description},
    );

    return _asMap(response);
  }

  static Future<Map<String, dynamic>> updateDepartment(
    int departmentId,
    Map<String, dynamic> data,
  ) async {
    final response = await ApiService.patch(
      '${_base}departments/$departmentId/',
      data,
    );

    return _asMap(response);
  }

  static Future<void> deleteDepartment(int departmentId) async {
    await ApiService.delete('${_base}departments/$departmentId/');
  }

  // ------------------------------------------------------------
  // SERVICES
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>> getServices(int branchId) async {
    final response = await ApiService.get(
      '${_base}branches/$branchId/services/',
    );

    return _asList(response);
  }

  static Future<Map<String, dynamic>> createService(
    int branchId, {
    required String name,
    String description = '',
    required num price,
    required int estimatedDurationMinutes,
    int? departmentId,
  }) async {
    final response = await ApiService.post(
      '${_base}branches/$branchId/services/',
      {
        'name': name,
        'description': description,
        'price': price,
        'estimated_duration_minutes': estimatedDurationMinutes,
        'department': departmentId,
      },
    );

    return _asMap(response);
  }

  static Future<Map<String, dynamic>> updateService(
    int serviceId,
    Map<String, dynamic> data,
  ) async {
    final response = await ApiService.patch(
      '${_base}services/$serviceId/',
      data,
    );

    return _asMap(response);
  }

  static Future<void> deleteService(int serviceId) async {
    await ApiService.delete('${_base}services/$serviceId/');
  }

  // ------------------------------------------------------------
  // PUBLIC / CUSTOMER DISCOVERY
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>> getPublicWorkshops({
    String? city,
    String? service,
    String? search,
  }) async {
    final query = <String, String>{};
    if (city != null && city.trim().isNotEmpty) {
      query['city'] = city.trim();
    }
    if (service != null && service.trim().isNotEmpty) {
      query['service'] = service.trim();
    }
    if (search != null && search.trim().isNotEmpty) {
      query['search'] = search.trim();
    }

    final uri = Uri.parse(ApiConfig.publicWorkshops)
        .replace(queryParameters: query.isEmpty ? null : query);
    final response = await ApiService.get(uri.toString());
    return _asList(response);
  }

  static Future<List<Map<String, dynamic>>> getPublicBranches({
    int? workshopId,
    String? city,
    String? service,
    String? search,
  }) async {
    final query = <String, String>{};
    if (workshopId != null) {
      query['workshop'] = workshopId.toString();
    }
    if (city != null && city.trim().isNotEmpty) {
      query['city'] = city.trim();
    }
    if (service != null && service.trim().isNotEmpty) {
      query['service'] = service.trim();
    }
    if (search != null && search.trim().isNotEmpty) {
      query['search'] = search.trim();
    }

    final uri = Uri.parse(ApiConfig.customerWorkshopBranches)
        .replace(queryParameters: query.isEmpty ? null : query);
    final response = await ApiService.get(uri.toString());
    return _asList(response);
  }

  static Future<List<Map<String, dynamic>>> getPublicBranchServices(
    int branchId, {
    int? departmentId,
    String? search,
  }) async {
    final query = <String, String>{};
    if (departmentId != null) {
      query['department'] = departmentId.toString();
    }
    if (search != null && search.trim().isNotEmpty) {
      query['search'] = search.trim();
    }

    final uri = Uri.parse(
      '${ApiConfig.customerWorkshopBranches}$branchId/services/',
    ).replace(queryParameters: query.isEmpty ? null : query);
    final response = await ApiService.get(uri.toString());
    return _asList(response);
  }

  static Future<Map<String, dynamic>> getAvailableSlots(
    int branchId, {
    required String date,
    int? serviceId,
  }) async {
    final query = <String, String>{'date': date};
    if (serviceId != null) {
      query['service'] = serviceId.toString();
    }

    final uri = Uri.parse(
      '${ApiConfig.customerWorkshopBranches}$branchId/available-slots/',
    ).replace(queryParameters: query);
    final response = await ApiService.get(uri.toString());
    return _asMap(response);
  }

  // ------------------------------------------------------------
  // OWNER SUSPENSION & RE-APPROVAL
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>> getOwnerSuspensionStatus() async {
    final response = await ApiService.get('${_base}owner/suspension-status/');
    return _asList(response);
  }

  static Future<List<Map<String, dynamic>>> getReapprovalRequests() async {
    final response = await ApiService.get('${_base}owner/reapproval-requests/');
    return _asList(response);
  }

  static Future<Map<String, dynamic>> submitReapprovalRequest({
    required int workshopId,
    required String message,
  }) async {
    final response = await ApiService.post(
      '${_base}owner/reapproval-requests/',
      {'workshop': workshopId, 'message': message},
    );
    return _asMap(response);
  }

  // ------------------------------------------------------------
  // BRANCH REGISTRATION APPLICATIONS
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>> getBranchApplications({
    int? workshopId,
  }) async {
    final url = workshopId != null
        ? '$_base$workshopId/branch-applications/'
        : '${_base}branch-applications/';
    final response = await ApiService.get(url);
    return _asList(response);
  }

  static Future<Map<String, dynamic>> submitBranchApplication({
    required int workshopId,
    required Map<String, String> fields,
    List<int>? documentBytes,
    String? documentFileName,
  }) async {
    final response = await ApiService.sendMultipart(
      'POST',
      '$_base$workshopId/branch-applications/',
      fields: fields,
      fileField: 'branch_document',
      fileBytes: documentBytes,
      fileName: documentFileName,
    );
    return _asMap(response);
  }

  // ------------------------------------------------------------
  // CUSTOMER WORKSHOP OWNER APPLICATIONS
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>>
  getWorkshopOwnerApplications() async {
    final response = await ApiService.get('${_base}applications/');
    return _asList(response);
  }

  static Future<Map<String, dynamic>> submitWorkshopOwnerApplication({
    required Map<String, String> fields,
    required List<int> documentBytes,
    required String documentFileName,
  }) async {
    final response = await ApiService.sendMultipart(
      'POST',
      '${_base}applications/',
      fields: fields,
      fileField: 'business_document',
      fileBytes: documentBytes,
      fileName: documentFileName,
    );
    return _asMap(response);
  }

  // ------------------------------------------------------------
  // BRANCH MANAGER INVITATIONS (OWNER SIDE)
  // ------------------------------------------------------------

  static Future<List<Map<String, dynamic>>> getBranchManagerInvitations(
    int branchId,
  ) async {
    final response = await ApiService.get(
      '${_base}branches/$branchId/manager-invitations/',
    );
    return _asList(response);
  }

  static Future<Map<String, dynamic>> createBranchManagerInvitation(
    int branchId, {
    required String email,
  }) async {
    final response = await ApiService.post(
      '${_base}branches/$branchId/manager-invitations/',
      {'email': email.trim()},
    );
    return _asMap(response);
  }

  static Future<Map<String, dynamic>> revokeBranchManagerInvitation(
    int invitationId,
  ) async {
    final response = await ApiService.post(
      '${_base}manager-invitations/$invitationId/revoke/',
      {},
    );
    return _asMap(response);
  }

  // ------------------------------------------------------------
  // WORKSHOP REVIEWS & RATINGS
  // ------------------------------------------------------------

  static Future<Map<String, dynamic>> getWorkshopReviews(
    int workshopId, {
    bool isPublic = true,
    int? branchId,
  }) async {
    final base = isPublic
        ? '${_base}public/$workshopId/reviews/'
        : '$_base$workshopId/reviews/';
    final uri = branchId != null
        ? Uri.parse(base).replace(queryParameters: {'branch': '$branchId'})
        : Uri.parse(base);
    final response = await ApiService.get(uri.toString());
    return _asMap(response);
  }

  static Future<Map<String, dynamic>> createWorkshopReview({
    required int workshopId,
    required int rating,
    String comment = '',
    int? appointmentId,
    int? repairJobId,
    int? branchId,
  }) async {
    final payload = <String, dynamic>{
      'rating': rating,
      'comment': comment.trim(),
      'appointment': ?appointmentId,
      'repair_job': ?repairJobId,
      'branch': ?branchId,
    };
    final response = await ApiService.post(
      '$_base$workshopId/reviews/',
      payload,
    );
    return _asMap(response);
  }

  static Future<Map<String, dynamic>> updateWorkshopReview(
    int reviewId, {
    required int rating,
    required String comment,
  }) async {
    final response = await ApiService.patch('${_base}reviews/$reviewId/', {
      'rating': rating,
      'comment': comment.trim(),
    });
    return _asMap(response);
  }

  static Future<void> deleteWorkshopReview(int reviewId) async {
    await ApiService.delete('${_base}reviews/$reviewId/');
  }
}
