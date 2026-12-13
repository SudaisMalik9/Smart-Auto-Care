import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_auto_care_new/screens/invoices_screen.dart';
import 'package:smart_auto_care_new/screens/notifications_screen.dart';
import 'package:smart_auto_care_new/screens/roadside_assistance_screen.dart';
import 'package:smart_auto_care_new/screens/service_tracking_screen.dart';

void main() {
  testWidgets('ServiceTrackingScreen displays booking details and timeline', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: ServiceTrackingScreen(
          bookingId: '#42',
          vehicle: 'Honda Civic (ABC-123)',
          workshop: 'AutoCare - Main Branch',
          service: 'Oil Change',
          mechanic: 'Ali Raza',
          currentStatus: 'In Progress',
        ),
      ),
    );

    expect(find.text('Service Tracking'), findsOneWidget);
    expect(find.text('#42'), findsOneWidget);
    expect(find.text('Honda Civic (ABC-123)'), findsOneWidget);
    expect(find.text('Oil Change'), findsOneWidget);
    expect(find.text('Ali Raza'), findsOneWidget);
    expect(find.text('Service In Progress'), findsOneWidget);
  });

  testWidgets('ServiceTrackingScreen displays cancelled status message', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: ServiceTrackingScreen(
          bookingId: '#99',
          currentStatus: 'Cancelled',
        ),
      ),
    );

    expect(
      find.text('This booking is currently marked as Cancelled.'),
      findsOneWidget,
    );
  });

  testWidgets('InvoicesScreen filters invoices by status and opens details', (
    WidgetTester tester,
  ) async {
    final sampleInvoices = [
      {
        'id': 1,
        'invoice_number': 'INV-20261213-AAA',
        'branch_name': 'Saddar Branch',
        'status': 'UNPAID',
        'subtotal': '3000.00',
        'discount': '0.00',
        'tax': '0.00',
        'total_amount': '3000.00',
        'amount_paid': '0.00',
        'balance_due': '3000.00',
        'items': [
          {
            'description': 'Full Synthetic Oil',
            'quantity': 1,
            'unit_price': '3000.00',
            'line_total': '3000.00',
          },
        ],
      },
      {
        'id': 2,
        'invoice_number': 'INV-20261210-BBB',
        'branch_name': 'Chaklala Branch',
        'status': 'PAID',
        'subtotal': '1500.00',
        'discount': '0.00',
        'tax': '0.00',
        'total_amount': '1500.00',
        'amount_paid': '1500.00',
        'balance_due': '0.00',
        'items': [],
      },
    ];

    await tester.pumpWidget(
      MaterialApp(home: InvoicesScreen(initialInvoices: sampleInvoices)),
    );

    expect(find.text('INV-20261213-AAA'), findsOneWidget);
    expect(find.text('INV-20261210-BBB'), findsOneWidget);

    // Filter to Paid only
    await tester.tap(find.widgetWithText(ChoiceChip, 'Paid'));
    await tester.pumpAndSettle();

    expect(find.text('INV-20261213-AAA'), findsNothing);
    expect(find.text('INV-20261210-BBB'), findsOneWidget);

    // Switch back to All and open invoice details bottom sheet
    await tester.tap(find.widgetWithText(ChoiceChip, 'All'));
    await tester.pumpAndSettle();

    await tester.tap(find.text('INV-20261213-AAA'));
    await tester.pumpAndSettle();

    expect(find.text('Line Items'), findsOneWidget);
    expect(find.text('Full Synthetic Oil (x1)'), findsOneWidget);
  });

  testWidgets('RoadsideAssistanceScreen displays help requests and action', (
    WidgetTester tester,
  ) async {
    final sampleRequests = [
      {
        'id': 10,
        'category_name': 'Battery Jump Start',
        'vehicle_name': '2022 Toyota Corolla',
        'description': 'Car battery died in parking lot.',
        'status': 'PENDING',
        'mechanic_name': '',
      },
      {
        'id': 11,
        'category_name': 'Flat Tyre',
        'vehicle_name': '2023 Honda Civic',
        'description': 'Rear left tyre puncture.',
        'status': 'ACCEPTED',
        'mechanic_name': 'usman_mech',
      },
    ];

    await tester.pumpWidget(
      MaterialApp(
        home: RoadsideAssistanceScreen(initialRequests: sampleRequests),
      ),
    );

    expect(find.text('Battery Jump Start'), findsOneWidget);
    expect(find.text('Request Mechanic'), findsOneWidget);
    expect(find.text('Flat Tyre'), findsOneWidget);
    expect(find.text('Assigned mechanic: usman_mech'), findsOneWidget);
  });

  testWidgets(
    'NotificationsScreen supports marking notifications read and deleting',
    (WidgetTester tester) async {
      final sampleNotifications = [
        {
          'id': 1,
          'notification_type': 'APPOINTMENT',
          'title': 'Booking Confirmed',
          'message': 'Your oil change is confirmed for tomorrow.',
          'is_read': false,
          'created_at': '2026-12-13T09:00:00Z',
        },
        {
          'id': 2,
          'notification_type': 'INVOICE',
          'title': 'Invoice Issued',
          'message': 'Invoice INV-101 is ready.',
          'is_read': false,
          'created_at': '2026-12-13T10:00:00Z',
        },
      ];

      await tester.pumpWidget(
        MaterialApp(
          home: NotificationsScreen(initialNotifications: sampleNotifications),
        ),
      );

      expect(find.text('Booking Confirmed'), findsOneWidget);
      expect(find.text('Mark all read'), findsOneWidget);

      await tester.tap(find.text('Mark all read'));
      await tester.pumpAndSettle();

      expect(find.text('Mark all read'), findsNothing);

      // Delete first notification
      await tester.tap(find.byTooltip('Delete notification').first);
      await tester.pumpAndSettle();

      expect(find.text('Booking Confirmed'), findsNothing);
      expect(find.text('Invoice Issued'), findsOneWidget);
    },
  );
}
