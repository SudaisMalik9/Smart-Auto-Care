import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_auto_care_new/screens/branch_manager_dashboard.dart';
import 'package:smart_auto_care_new/screens/mechanic_job_details_screen.dart';
import 'package:smart_auto_care_new/screens/service_tracking_screen.dart';
import 'package:smart_auto_care_new/screens/vehicle_owner_dashboard.dart';
import 'package:smart_auto_care_new/screens/workshop_chat_screen.dart';
import 'package:smart_auto_care_new/services/auth_service.dart';
import 'package:smart_auto_care_new/services/push_notification_service.dart';

void main() {
  testWidgets(
    'WorkshopChatScreen(showAppBar: true) renders inside Scaffold without Material crash',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: WorkshopChatScreen(
            showAppBar: true,
            initialConversations: [
              {
                'id': 1,
                'customer_name': 'Ayesha Khan',
                'workshop_name': 'Apex Motors',
                'branch_name': 'Saddar Branch',
                'subject': 'Brake check enquiry',
                'status': 'OPEN',
              },
            ],
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byType(Scaffold), findsOneWidget);
      expect(find.byType(AppBar), findsOneWidget);
      expect(find.text('Customer Chats'), findsOneWidget);
      expect(find.text('Ayesha Khan'), findsOneWidget);
    },
  );

  testWidgets(
    'BranchManagerDashboard opens Customer Chat with AppBar and back navigation',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: BranchManagerDashboard(
            initialProfile: {
              'id': 20,
              'role': 'BRANCH_MANAGER',
              'is_approved': true,
              'branch_id': 5,
            },
            initialBranch: {
              'id': 5,
              'name': 'Blue Area Branch',
              'workshop_name': 'Apex Motors',
              'city': 'Islamabad',
            },
          ),
        ),
      );
      await tester.pumpAndSettle();

      final chatTile = find.text('Customer Chat');
      await tester.scrollUntilVisible(chatTile, 200);
      await tester.tap(chatTile);
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      expect(tester.takeException(), isNull);
      expect(find.text('Customer Chats'), findsOneWidget);
      expect(
        find.descendant(
          of: find.byType(WorkshopChatScreen),
          matching: find.byType(AppBar),
        ),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'MechanicJobDetailsScreen supports all 8 authoritative backend RepairJob statuses',
    (WidgetTester tester) async {
      const statuses = {
        'VEHICLE_RECEIVED': 'Vehicle Received',
        'INSPECTION': 'Inspection',
        'AWAITING_CUSTOMER_APPROVAL': 'Awaiting Customer Approval',
        'AWAITING_PARTS': 'Awaiting Parts',
        'IN_PROGRESS': 'In Progress',
        'QUALITY_CHECK': 'Quality Check',
        'COMPLETED': 'Completed',
        'CANCELLED': 'Cancelled',
      };

      for (final entry in statuses.entries) {
        await tester.pumpWidget(
          MaterialApp(
            home: MechanicJobDetailsScreen(
              key: ValueKey(entry.key),
              jobId: 'REP-900',
              customerName: 'Ali',
              vehicle: 'Honda Civic',
              status: entry.key,
            ),
          ),
        );

        expect(find.text(entry.value), findsOneWidget);
      }
    },
  );

  testWidgets(
    'ServiceTrackingScreen formats all 8 backend RepairJob statuses cleanly',
    (WidgetTester tester) async {
      const statuses = {
        'VEHICLE_RECEIVED': 'Vehicle Received',
        'INSPECTION': 'Inspection',
        'AWAITING_CUSTOMER_APPROVAL': 'Awaiting Customer Approval',
        'AWAITING_PARTS': 'Awaiting Parts',
        'IN_PROGRESS': 'In Progress',
        'QUALITY_CHECK': 'Quality Check',
        'COMPLETED': 'Completed',
        'CANCELLED': 'Cancelled',
      };

      for (final entry in statuses.entries) {
        await tester.pumpWidget(
          MaterialApp(
            home: ServiceTrackingScreen(
              key: ValueKey(entry.key),
              bookingId: 'REP-901',
              vehicle: 'Honda Civic',
              workshop: 'Apex Motors',
              service: 'Oil Change',
              currentStatus: entry.key,
            ),
          ),
        );

        expect(find.text(entry.value), findsOneWidget);
      }
    },
  );

  testWidgets(
    'VehicleOwnerDashboard root AppBar does not render a manual back arrow',
    (WidgetTester tester) async {
      await tester.pumpWidget(const MaterialApp(home: VehicleOwnerDashboard()));
      await tester.pump();

      expect(find.byIcon(Icons.arrow_back_rounded), findsNothing);
    },
  );

  group('FCM logout payload and token lifecycle', () {
    test('buildLogoutPayload includes device_token when non-empty', () {
      expect(
        AuthService.buildLogoutPayload(deviceToken: ' fcm-token-123 '),
        equals({'device_token': 'fcm-token-123'}),
      );
      expect(AuthService.buildLogoutPayload(deviceToken: ''), isEmpty);
      expect(AuthService.buildLogoutPayload(deviceToken: '   '), isEmpty);
      expect(AuthService.buildLogoutPayload(), isEmpty);
    });

    test(
      'getCurrentToken returns null safely when Firebase is not initialized',
      () async {
        final token = await PushNotificationService.getCurrentToken();
        expect(token, isNull);
      },
    );
  });
}
