import 'dart:typed_data';

import 'api_config.dart';
import 'api_service.dart';

class BillingService {
  static String get _base => ApiConfig.billingInvoices;

  static List<Map<String, dynamic>> _asList(dynamic response) {
    dynamic data = response;

    if (data is Map && data['results'] is List) {
      data = data['results'];
    }

    if (data is! List) {
      throw Exception('The server returned an unexpected billing list.');
    }

    return data.map((item) => Map<String, dynamic>.from(item as Map)).toList();
  }

  static Map<String, dynamic> _asMap(dynamic response) {
    if (response is! Map) {
      throw Exception('The server returned an unexpected billing response.');
    }

    return Map<String, dynamic>.from(response);
  }

  // GET /api/billing/invoices/?branch=&status=
  static Future<List<Map<String, dynamic>>> getInvoices({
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

  // GET /api/billing/invoices/{invoiceId}/
  static Future<Map<String, dynamic>> getInvoiceDetails(int invoiceId) async {
    final response = await ApiService.get('$_base$invoiceId/');
    return _asMap(response);
  }

  // POST /api/billing/invoices/
  static Future<Map<String, dynamic>> createInvoice({
    required int repairJobId,
    required List<Map<String, dynamic>> items,
    num discount = 0,
    num tax = 0,
    String notes = '',
  }) async {
    final response = await ApiService.post(_base, {
      'repair_job_id': repairJobId,
      'items': items,
      'discount': discount,
      'tax': tax,
      'notes': notes,
    });
    return _asMap(response);
  }

  // GET /api/billing/invoices/{invoiceId}/bill-image/
  static Future<Uint8List> getInvoiceBillImageBytes(int invoiceId) async {
    return ApiService.getBytes('$_base$invoiceId/bill-image/');
  }

  // PATCH /api/billing/invoices/{invoiceId}/bill-image/
  static Future<Map<String, dynamic>> uploadInvoiceBillImage(
    int invoiceId, {
    required List<int> bytes,
    required String fileName,
  }) async {
    final response = await ApiService.sendMultipart(
      'PATCH',
      '$_base$invoiceId/bill-image/',
      fileField: 'bill_image',
      fileBytes: bytes,
      fileName: fileName,
    );
    return _asMap(response);
  }

  // GET /api/billing/invoices/{invoiceId}/payments/
  static Future<List<Map<String, dynamic>>> getInvoicePayments(
    int invoiceId,
  ) async {
    final response = await ApiService.get('$_base$invoiceId/payments/');
    return _asList(response);
  }

  // POST /api/billing/invoices/{invoiceId}/payments/
  static Future<Map<String, dynamic>> recordCashPayment(
    int invoiceId, {
    required num amount,
    String referenceNumber = '',
    String notes = '',
  }) async {
    final response = await ApiService.post('$_base$invoiceId/payments/', {
      'amount': amount,
      'reference_number': referenceNumber,
      'notes': notes,
    });
    return _asMap(response);
  }
}
