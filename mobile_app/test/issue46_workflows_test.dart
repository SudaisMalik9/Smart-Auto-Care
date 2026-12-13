import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_auto_care_new/screens/mechanic_dashboard.dart';
import 'package:smart_auto_care_new/screens/my_vehicles_screen.dart';
import 'package:smart_auto_care_new/screens/service_tracking_screen.dart';

void main() {
  testWidgets(
    'MyVehiclesScreen shows empty state without fake fallback vehicles',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(home: MyVehiclesScreen(initialVehicles: [])),
      );

      expect(find.text('No vehicles registered yet.'), findsOneWidget);
      expect(find.textContaining('Honda Civic'), findsNothing);
      expect(find.textContaining('Toyota Corolla'), findsNothing);
    },
  );

  testWidgets('MyVehiclesScreen displays and removes provided vehicles', (
    WidgetTester tester,
  ) async {
    final vehicles = [
      {
        'id': 7,
        'make': 'Suzuki',
        'model': 'Swift',
        'year': 2024,
        'registration_number': 'ISB-777',
        'fuel_type': 'PETROL',
        'transmission': 'AUTOMATIC',
        'color': 'Blue',
      },
    ];

    await tester.pumpWidget(
      MaterialApp(home: MyVehiclesScreen(initialVehicles: vehicles)),
    );

    expect(find.text('Suzuki Swift (2024)'), findsOneWidget);
    expect(find.text('ISB-777'), findsOneWidget);

    await tester.tap(find.byTooltip('Remove vehicle'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Remove'));
    await tester.pumpAndSettle();

    expect(find.text('No vehicles registered yet.'), findsOneWidget);
  });

  testWidgets(
    'ServiceTrackingScreen lets customers approve pending inspection estimates',
    (WidgetTester tester) async {
      final approvals = [
        {
          'id': 33,
          'inspection_findings': 'Worn front brake discs',
          'amount': '8500.00',
          'decision': 'PENDING',
        },
      ];

      await tester.pumpWidget(
        MaterialApp(
          home: ServiceTrackingScreen(
            bookingId: 'REP-50',
            currentStatus: 'AWAITING_APPROVAL',
            initialApprovals: approvals,
          ),
        ),
      );

      final approveButton = find.widgetWithText(ElevatedButton, 'Approve');
      await tester.scrollUntilVisible(approveButton, 200);
      await tester.ensureVisible(approveButton);
      await tester.pumpAndSettle();
      expect(find.text('Worn front brake discs'), findsOneWidget);
      expect(find.text('Estimated Cost: Rs. 8500.00'), findsOneWidget);

      await tester.tap(approveButton);
      await tester.pumpAndSettle();

      expect(find.text('APPROVED'), findsOneWidget);
      expect(find.widgetWithText(ElevatedButton, 'Approve'), findsNothing);
    },
  );

  testWidgets(
    'MechanicDashboard shows assigned appointments and repair jobs across tabs',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: MechanicDashboard(
            initialAppointments: [
              {
                'id': 12,
                'service_name': 'AC Gas Refill',
                'customer_name': 'Bilal Ahmed',
                'status': 'CONFIRMED',
                'status_display': 'Confirmed',
                'vehicle_details': {
                  'make': 'Honda',
                  'model': 'City',
                  'registration_number': 'RWP-112',
                },
              },
            ],
            initialRepairs: [
              {
                'id': 45,
                'job_number': 'REP-2026-045',
                'vehicle_name': '2022 Honda City',
                'status': 'IN_PROGRESS',
              },
            ],
          ),
        ),
      );

      expect(find.text('AC Gas Refill'), findsOneWidget);
      expect(find.text('Start Service'), findsOneWidget);

      await tester.tap(find.text('Repairs'));
      await tester.pumpAndSettle();

      expect(find.text('REP-2026-045'), findsOneWidget);
    },
  );
}
