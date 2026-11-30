
import 'api_config.dart';
import 'api_service.dart';

class ChatService {
  // Get available workshops.
  static Future<List<dynamic>> getWorkshops() async {
    final response = await ApiService.get(
      ApiConfig.chatWorkshops,
    );

    if (response is List) {
      return response;
    }

    throw Exception('Unable to load workshops.');
  }

  // Get all conversations for the logged-in user.
  static Future<List<dynamic>> getConversations() async {
    final response = await ApiService.get(
      ApiConfig.chatConversations,
    );

    if (response is List) {
      return response;
    }

    throw Exception('Unable to load conversations.');
  }

  // Start a conversation with a workshop.
  static Future<dynamic> startConversation(int workshopId) async {
    return ApiService.post(
      ApiConfig.chatConversations,
      {
        'workshop_id': workshopId,
      },
    );
  }

  // Get messages belonging to a conversation.
  static Future<List<dynamic>> getMessages(int conversationId) async {
    final url =
        '${ApiConfig.chatConversations}$conversationId/messages/';

    final response = await ApiService.get(url);

    if (response is List) {
      return response;
    }

    throw Exception('Unable to load messages.');
  }

  // Send a message.
  static Future<dynamic> sendMessage(
      int conversationId,
      String message,
      ) async {
    final url =
        '${ApiConfig.chatConversations}$conversationId/messages/';

    return ApiService.post(
      url,
      {
        'text': message,
      },
    );
  }
}
