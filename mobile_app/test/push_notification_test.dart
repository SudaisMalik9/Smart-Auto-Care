import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:smart_auto_care_new/screens/notifications_screen.dart';
import 'package:smart_auto_care_new/services/push_notification_service.dart';

void main() {
  group('PushNotificationService rich payload parsing', () {
    test('parses chat data-only Android push with reply capability', () {
      final parsed = PushNotificationService.parseNotificationPayload({
        'notification_id': '15',
        'conversation_id': '7',
        'category': 'CHAT',
        'title': 'Apex Workshop',
        'body': 'Your oil change is complete!',
        'can_reply': 'true',
        'related_url': '/chat/conversations/7/messages/',
      });

      expect(parsed['notification_id'], 15);
      expect(parsed['conversation_id'], 7);
      expect(parsed['category'], 'CHAT');
      expect(parsed['can_reply'], isTrue);
      expect(
        PushNotificationService.formatBannerText(parsed),
        'Apex Workshop: Your oil change is complete!',
      );
    });

    test('parses non-chat service alert with can_reply false', () {
      final parsed = PushNotificationService.parseNotificationPayload({
        'notification_id': '22',
        'category': 'INVOICE',
        'title': 'New invoice issued',
        'body': 'Invoice INV-1001 total: 3500.00.',
        'can_reply': 'false',
        'related_url': '/billing/invoices/4',
      });

      expect(parsed['notification_id'], 22);
      expect(parsed['conversation_id'], 0);
      expect(parsed['can_reply'], isFalse);
      expect(
        PushNotificationService.formatBannerText(parsed),
        'New invoice issued: Invoice INV-1001 total: 3500.00.',
      );
    });
  });

  testWidgets(
    'NotificationsScreen shows Reply and Mark read actions for chat',
    (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: NotificationsScreen(
            initialNotifications: [
              {
                'id': 10,
                'title': 'New chat message',
                'message': 'Apex Workshop: Ready for pickup',
                'notification_type': 'SYSTEM',
                'related_url': '/chat/conversations/3/messages/',
                'is_read': false,
                'created_at': '2026-12-27T08:00:00Z',
              },
              {
                'id': 11,
                'title': 'New invoice issued',
                'message': 'Invoice INV-42 issued: 4500.00',
                'notification_type': 'INVOICE',
                'related_url': '/billing/invoices/42',
                'is_read': false,
                'created_at': '2026-12-27T08:05:00Z',
              },
            ],
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Reply'), findsOneWidget);
      expect(find.text('Mark read'), findsNWidgets(2));

      // Tapping Mark read marks the first notification read immediately.
      await tester.tap(find.text('Mark read').first);
      await tester.pumpAndSettle();

      expect(find.text('Mark read'), findsOneWidget);
    },
  );
}
