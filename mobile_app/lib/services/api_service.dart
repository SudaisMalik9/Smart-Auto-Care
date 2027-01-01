import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

class ApiService {
  static String? authToken;

  static const Duration requestTimeout = Duration(seconds: 15);
  static const Duration multipartTimeout = Duration(seconds: 30);

  static Map<String, String> get _headers => {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
    if (authToken != null) 'Authorization': 'Token $authToken',
  };

  static Map<String, String> get _authOnlyHeaders => {
    if (authToken != null) 'Authorization': 'Token $authToken',
  };

  static Future<dynamic> get(String url) async {
    try {
      final response = await http
          .get(Uri.parse(url), headers: _headers)
          .timeout(requestTimeout);
      return _handleResponse(response);
    } on TimeoutException {
      throw Exception(
        'Request timed out after ${requestTimeout.inSeconds}s. Please check your connection.',
      );
    }
  }

  static Future<Uint8List> getBytes(String url) async {
    try {
      final response = await http
          .get(Uri.parse(url), headers: _authOnlyHeaders)
          .timeout(multipartTimeout);
      if (response.statusCode >= 200 && response.statusCode < 300) {
        return response.bodyBytes;
      }
      throw Exception(
        'Binary request failed (${response.statusCode}): ${_summarizeNonJsonBody(response.body)}',
      );
    } on TimeoutException {
      throw Exception(
        'Download timed out after ${multipartTimeout.inSeconds}s. Please try again.',
      );
    }
  }

  static Future<dynamic> post(String url, Map<String, dynamic> data) async {
    try {
      final response = await http
          .post(Uri.parse(url), headers: _headers, body: jsonEncode(data))
          .timeout(requestTimeout);
      return _handleResponse(response);
    } on TimeoutException {
      throw Exception(
        'Request timed out after ${requestTimeout.inSeconds}s. Please check your connection.',
      );
    }
  }

  static Future<dynamic> patch(String url, Map<String, dynamic> data) async {
    try {
      final response = await http
          .patch(Uri.parse(url), headers: _headers, body: jsonEncode(data))
          .timeout(requestTimeout);
      return _handleResponse(response);
    } on TimeoutException {
      throw Exception(
        'Request timed out after ${requestTimeout.inSeconds}s. Please check your connection.',
      );
    }
  }

  static Future<dynamic> delete(
    String url, {
    Map<String, dynamic>? data,
  }) async {
    try {
      final response = await http
          .delete(
            Uri.parse(url),
            headers: _headers,
            body: data != null ? jsonEncode(data) : null,
          )
          .timeout(requestTimeout);
      return _handleResponse(response);
    } on TimeoutException {
      throw Exception(
        'Request timed out after ${requestTimeout.inSeconds}s. Please check your connection.',
      );
    }
  }

  static Future<dynamic> sendMultipart(
    String method,
    String url, {
    Map<String, String> fields = const {},
    String? fileField,
    List<int>? fileBytes,
    String? fileName,
  }) async {
    try {
      final request = http.MultipartRequest(method, Uri.parse(url));
      request.headers.addAll(_authOnlyHeaders);
      request.headers['Accept'] = 'application/json';
      request.fields.addAll(fields);

      if (fileField != null &&
          fileBytes != null &&
          fileBytes.isNotEmpty &&
          fileName != null &&
          fileName.isNotEmpty) {
        request.files.add(
          http.MultipartFile.fromBytes(
            fileField,
            fileBytes,
            filename: fileName,
          ),
        );
      }

      final streamed = await request.send().timeout(multipartTimeout);
      final response = await http.Response.fromStream(streamed)
          .timeout(multipartTimeout);
      return _handleResponse(response);
    } on TimeoutException {
      throw Exception(
        'Upload timed out after ${multipartTimeout.inSeconds}s. Please try again.',
      );
    }
  }

  static String _summarizeNonJsonBody(String raw) {
    final trimmed = raw.trim();
    if (trimmed.isEmpty) return 'Empty response';
    if (trimmed.startsWith('<!DOCTYPE') ||
        trimmed.startsWith('<html') ||
        trimmed.startsWith('<HTML')) {
      return 'Server returned an HTML error page (service temporarily unavailable).';
    }
    return trimmed.length > 180 ? '${trimmed.substring(0, 180)}...' : trimmed;
  }

  static dynamic parseResponse(int statusCode, String rawBody) {
    dynamic decoded;
    bool isJson = false;
    if (rawBody.trim().isNotEmpty) {
      try {
        decoded = jsonDecode(rawBody);
        isJson = true;
      } catch (_) {
        isJson = false;
      }
    }

    if (statusCode >= 200 && statusCode < 300) {
      if (rawBody.trim().isEmpty) return null;
      if (isJson) return decoded;
      throw Exception(
        'Unexpected non-JSON response ($statusCode): ${_summarizeNonJsonBody(rawBody)}',
      );
    }

    if (isJson) {
      if (decoded is Map) {
        final detail =
            decoded['detail'] ?? decoded['error'] ?? decoded['message'];
        if (detail != null && detail.toString().trim().isNotEmpty) {
          throw Exception('Request failed ($statusCode): $detail');
        }
      }
      throw Exception('Request failed ($statusCode): $decoded');
    }

    throw Exception(
      'Request failed ($statusCode): ${_summarizeNonJsonBody(rawBody)}',
    );
  }

  static dynamic _handleResponse(http.Response response) {
    return parseResponse(response.statusCode, response.body);
  }
}
