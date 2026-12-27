import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

class ApiService {
  static String? authToken;

  static Map<String, String> get _headers => {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
    if (authToken != null) 'Authorization': 'Token $authToken',
  };

  static Map<String, String> get _authOnlyHeaders => {
    if (authToken != null) 'Authorization': 'Token $authToken',
  };

  static Future<dynamic> get(String url) async {
    final response = await http.get(Uri.parse(url), headers: _headers);
    return _handleResponse(response);
  }

  static Future<Uint8List> getBytes(String url) async {
    final response = await http.get(Uri.parse(url), headers: _authOnlyHeaders);
    if (response.statusCode >= 200 && response.statusCode < 300) {
      return response.bodyBytes;
    }
    throw Exception(
      'Binary request failed (${response.statusCode}): ${response.body}',
    );
  }

  static Future<dynamic> post(String url, Map<String, dynamic> data) async {
    final response = await http.post(
      Uri.parse(url),
      headers: _headers,
      body: jsonEncode(data),
    );
    return _handleResponse(response);
  }

  static Future<dynamic> patch(String url, Map<String, dynamic> data) async {
    final response = await http.patch(
      Uri.parse(url),
      headers: _headers,
      body: jsonEncode(data),
    );
    return _handleResponse(response);
  }

  static Future<dynamic> delete(
    String url, {
    Map<String, dynamic>? data,
  }) async {
    final response = await http.delete(
      Uri.parse(url),
      headers: _headers,
      body: data != null ? jsonEncode(data) : null,
    );
    return _handleResponse(response);
  }

  static Future<dynamic> sendMultipart(
    String method,
    String url, {
    Map<String, String> fields = const {},
    String? fileField,
    List<int>? fileBytes,
    String? fileName,
  }) async {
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
        http.MultipartFile.fromBytes(fileField, fileBytes, filename: fileName),
      );
    }

    final streamed = await request.send();
    final response = await http.Response.fromStream(streamed);
    return _handleResponse(response);
  }

  static dynamic _handleResponse(http.Response response) {
    final body = response.body.isEmpty ? null : jsonDecode(response.body);

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return body;
    }

    throw Exception(
      'Request failed (${response.statusCode}): ${body ?? response.body}',
    );
  }
}
