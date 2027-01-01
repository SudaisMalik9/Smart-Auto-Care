import 'api_config.dart';
import 'api_service.dart';

class ChatService {
  // Get conversations for the logged-in user.
  static Future<List<Map<String, dynamic>>> getConversations() async {
    dynamic response = await ApiService.get(ApiConfig.chatConversations);

    if (response is Map && response['results'] is List) {
      response = response['results'];
    }

    if (response is! List) {
      throw Exception('Unable to load conversations.');
    }

    return response
        .map((item) => Map<String, dynamic>.from(item as Map))
        .toList();
  }

  // Get active workshop branches available to customers.
  static Future<List<Map<String, dynamic>>> getAvailableBranches() async {
    dynamic response = await ApiService.get(ApiConfig.customerWorkshopBranches);

    if (response is Map && response['results'] is List) {
      response = response['results'];
    }

    if (response is! List) {
      throw Exception('Unable to load available workshops.');
    }

    return response
        .map((item) => Map<String, dynamic>.from(item as Map))
        .toList();
  }

  // Start a conversation with a workshop branch.
  static Future<Map<String, dynamic>> startConversation({
    required int branchId,
    String subject = '',
  }) async {
    final response = await ApiService.post(ApiConfig.chatConversations, {
      'branch': branchId,
      'subject': subject,
    });

    return Map<String, dynamic>.from(response);
  }

  // Get messages for a conversation.
  static Future<List<Map<String, dynamic>>> getMessages(
    int conversationId,
  ) async {
    final url = '${ApiConfig.chatConversations}$conversationId/messages/';

    dynamic response = await ApiService.get(url);

    if (response is Map && response['results'] is List) {
      response = response['results'];
    }

    if (response is! List) {
      throw Exception('Unable to load messages.');
    }

    return response
        .map((item) => Map<String, dynamic>.from(item as Map))
        .toList();
  }

  // Send a message.
  static Future<Map<String, dynamic>> sendMessage({
    required int conversationId,
    required String content,
  }) async {
    final url = '${ApiConfig.chatConversations}$conversationId/messages/';

    final response = await ApiService.post(url, {'content': content});

    return Map<String, dynamic>.from(response);
  }
}
