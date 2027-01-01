import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_auto_care_new/screens/mechanic_job_details_screen.dart';
import 'package:smart_auto_care_new/screens/roadside_assistance_screen.dart';

void main() {
  testWidgets(
    'MechanicJobDetailsScreen renders job details and updates status',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: MechanicJobDetailsScreen(
            jobId: 'REP-201',
            customerName: 'Usman Tariq',
            vehicle: 'Toyota Corolla',
            registrationNumber: 'ICT-901',
            serviceName: 'Brake Pad Replacement',
            description: 'Squeaking sound when braking.',
            bookingDate: '13 Dec 2026',
            workshopName: 'Saddar Branch',
            status: 'VEHICLE_RECEIVED',
          ),
        ),
      );

      expect(find.text('Job ID: REP-201'), findsOneWidget);
      expect(find.text('Usman Tariq'), findsOneWidget);
      expect(find.text('Toyota Corolla'), findsOneWidget);
      expect(find.text('Vehicle Received'), findsOneWidget);

      final inProgressButton = find.widgetWithText(
        OutlinedButton,
        'In Progress',
      );
      await tester.scrollUntilVisible(inProgressButton, 200);
      await tester.ensureVisible(inProgressButton);
      await tester.pumpAndSettle();
      await tester.tap(inProgressButton);
      await tester.pumpAndSettle();

      expect(find.text('In Progress (Current)'), findsOneWidget);
    },
  );

  testWidgets(
    'RoadsideAssistanceScreen mechanic mode supports accept and resolve flow',
    (WidgetTester tester) async {
      final sampleRequests = [
        {
          'id': 55,
          'category_name': 'Engine Overheating',
          'vehicle_name': '2021 Suzuki Alto',
          'description': 'Steam coming from radiator on highway.',
          'status': 'REQUESTED',
          'mechanic_name': '',
        },
      ];

      await tester.pumpWidget(
        MaterialApp(
          home: RoadsideAssistanceScreen(
            initialRequests: sampleRequests,
            isMechanicMode: true,
          ),
        ),
      );

      expect(find.text('New Help Request'), findsNothing);
      expect(find.text('Engine Overheating'), findsOneWidget);
      expect(find.text('Accept Request'), findsOneWidget);

      await tester.tap(find.text('Accept Request'));
      await tester.pumpAndSettle();

      expect(find.text('ACCEPTED'), findsOneWidget);
      expect(find.text('Mark Resolved'), findsOneWidget);

      await tester.tap(find.text('Mark Resolved'));
      await tester.pumpAndSettle();

      expect(find.text('RESOLVED'), findsOneWidget);
      expect(find.text('Mark Resolved'), findsNothing);
    },
  );
}
