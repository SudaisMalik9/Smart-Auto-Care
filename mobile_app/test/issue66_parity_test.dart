import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_auto_care_new/screens/branch_operations_screen.dart';
import 'package:smart_auto_care_new/screens/invoices_screen.dart';
import 'package:smart_auto_care_new/screens/workshop_registration_screen.dart';

void main() {
  group('WorkshopRegistrationScreen validation & UI', () {
    test('validateDocument enforces allowed extensions and 5 MB limit', () {
      expect(
        WorkshopRegistrationScreen.validateDocument('license.pdf', 1024),
        isNull,
      );
      expect(
        WorkshopRegistrationScreen.validateDocument('shop.png', 2048),
        isNull,
      );
      expect(
        WorkshopRegistrationScreen.validateDocument('script.exe', 1024),
        isNotNull,
      );
      expect(
        WorkshopRegistrationScreen.validateDocument(
          'huge.pdf',
          6 * 1024 * 1024,
        ),
        isNotNull,
      );
    });

    testWidgets('displays rejected application and allows resubmission', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: WorkshopRegistrationScreen(
            initialApplications: [
              {
                'id': 1,
                'business_name': 'Apex Auto Care',
                'business_address': 'Blue Area',
                'city': 'Islamabad',
                'status': 'REJECTED',
                'admin_note': 'Please upload a clearer trade license.',
              },
            ],
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Apex Auto Care'), findsOneWidget);
      expect(find.text('REJECTED'), findsOneWidget);
      expect(
        find.textContaining('Please upload a clearer trade license.'),
        findsOneWidget,
      );
      expect(find.text('Resubmit Application'), findsOneWidget);
    });
  });

  testWidgets(
    'BranchBookingsScreen renders Confirm/Reschedule/Reject for PENDING and Assign Mechanic for CONFIRMED',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: BranchBookingsScreen(
            branchId: 5,
            branchName: 'Saddar Branch',
            initialBookings: [
              {
                'id': 101,
                'customer_name': 'Ali Raza',
                'service_name': 'Oil Change',
                'status': 'PENDING',
              },
              {
                'id': 102,
                'customer_name': 'Sara Khan',
                'service_name': 'Brake Service',
                'status': 'CONFIRMED',
              },
            ],
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Confirm'), findsOneWidget);
      expect(find.text('Reschedule'), findsOneWidget);
      expect(find.text('Reject'), findsOneWidget);
      expect(find.text('Assign Mechanic'), findsOneWidget);
      expect(find.text('Create Job'), findsOneWidget);
    },
  );

  testWidgets(
    'BranchServicesDepartmentsScreen renders branch departments and services',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: BranchServicesDepartmentsScreen(
            branchId: 5,
            branchName: 'Saddar Branch',
            initialDepartments: [
              {'id': 1, 'name': 'Mechanical', 'description': 'Engine & brakes'},
            ],
            initialServices: [
              {
                'id': 2,
                'name': 'Engine Tune-Up',
                'price': '4500',
                'estimated_duration_minutes': 60,
              },
            ],
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Mechanical'), findsOneWidget);
      expect(find.text('Engine Tune-Up'), findsOneWidget);
    },
  );

  testWidgets('InvoicesScreen Create Invoice dialog supports multiple items', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: InvoicesScreen(initialInvoices: [], canManage: true),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Create Invoice'));
    await tester.pumpAndSettle();

    expect(find.text('Item #1'), findsOneWidget);
    expect(find.text('Item #2'), findsNothing);

    await tester.tap(find.text('Add Item'));
    await tester.pumpAndSettle();

    expect(find.text('Item #2'), findsOneWidget);
  });
}
