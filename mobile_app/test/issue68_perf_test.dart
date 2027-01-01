import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_auto_care_new/screens/chat_conversation_screen.dart';
import 'package:smart_auto_care_new/services/api_service.dart';

void main() {
  group('ApiService safe non-JSON handling and timeouts', () {
    test('defines sensible request and multipart timeouts', () {
      expect(ApiService.requestTimeout.inSeconds, greaterThanOrEqualTo(10));
      expect(ApiService.multipartTimeout.inSeconds, greaterThanOrEqualTo(20));
    });

    test('parses valid 200 JSON cleanly', () {
      final result = ApiService.parseResponse(200, '{"status":"ok"}');
      expect(result, equals({'status': 'ok'}));
    });

    test('handles 502 HTML gateway error without FormatException', () {
      expect(
        () => ApiService.parseResponse(
          502,
          '<!DOCTYPE html><html><body>502 Bad Gateway</body></html>',
        ),
        throwsA(
          isA<Exception>().having(
            (e) => e.toString(),
            'message',
            contains('HTML error page'),
          ),
        ),
      );
    });

    test('extracts DRF detail message from JSON errors', () {
      expect(
        () => ApiService.parseResponse(
          429,
          '{"detail":"Too many requests. Try again in 45s."}',
        ),
        throwsA(
          isA<Exception>().having(
            (e) => e.toString(),
            'message',
            contains('Too many requests'),
          ),
        ),
      );
    });
  });

  testWidgets(
    'ChatConversationScreen renders initialMessages without spinner',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: ChatConversationScreen(
            conversationId: 7,
            title: 'Apex Motors',
            initialMessages: [
              {
                'id': 1,
                'sender': 2,
                'sender_name': 'Apex Motors',
                'content': 'Your car is ready for pickup!',
                'created_at': '2027-01-01T10:00:00Z',
              },
            ],
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byType(CircularProgressIndicator), findsNothing);
      expect(find.text('Your car is ready for pickup!'), findsOneWidget);
    },
  );
}
