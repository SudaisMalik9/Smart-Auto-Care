import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_auto_care_new/screens/branch_manager_dashboard.dart';
import 'package:smart_auto_care_new/screens/branch_manager_invite_screen.dart';
import 'package:smart_auto_care_new/screens/maintenance_reminders_screen.dart';
import 'package:smart_auto_care_new/screens/my_vehicles_screen.dart';
import 'package:smart_auto_care_new/services/api_config.dart';
import 'package:smart_auto_care_new/services/branch_manager_service.dart';

void main() {
  group('Issue #52 API config & deep-link parsing', () {
    test('extractInviteToken parses deep links, paths, and raw tokens', () {
      expect(
        BranchManagerService.extractInviteToken(
          'smartautocare://branch-manager-invite?token=uuid-1234-abcd',
        ),
        'uuid-1234-abcd',
      );
      expect(
        BranchManagerService.extractInviteToken(
          '/branch-manager-invite?token=uuid-9999',
        ),
        'uuid-9999',
      );
      expect(
        BranchManagerService.extractInviteToken('raw-uuid-token'),
        'raw-uuid-token',
      );
      expect(BranchManagerService.extractInviteToken('   '), isNull);
    });

    test('new reminder and branch manager endpoints match API contract', () {
      expect(
        ApiConfig.customerReminders,
        '${ApiConfig.baseUrl}customers/reminders/',
      );
      expect(
        ApiConfig.branchManagerBranch,
        '${ApiConfig.baseUrl}workshops/manager/branch/',
      );
      expect(
        ApiConfig.branchManagerInvitations,
        '${ApiConfig.baseUrl}workshops/manager-invitations/',
      );
    });
  });

  testWidgets('MyVehiclesScreen displays vehicle_type and current_mileage', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: MyVehiclesScreen(
          initialVehicles: [
            {
              'id': 1,
              'make': 'Toyota',
              'model': 'Fortuner',
              'year': 2024,
              'registration_number': 'ISB-404',
              'vehicle_type': 'SUV',
              'current_mileage': 45200,
              'fuel_type': 'DIESEL',
              'transmission': 'AUTOMATIC',
            },
          ],
        ),
      ),
    );

    expect(find.text('SUV'), findsOneWidget);
    expect(find.text('45200 km'), findsOneWidget);
  });

  testWidgets(
    'MaintenanceRemindersScreen shows DUE/OVERDUE badges and completes reminder',
    (WidgetTester tester) async {
      final reminders = [
        {
          'id': 1,
          'vehicle': 10,
          'vehicle_display': '2023 Honda Civic (ICT-2023)',
          'vehicle_current_mileage': 44800,
          'title': 'Engine Oil Change',
          'due_mileage': 45000,
          'remaining_km': 200,
          'interval_km': 5000,
          'status': 'DUE',
        },
        {
          'id': 2,
          'vehicle': 10,
          'vehicle_display': '2023 Honda Civic (ICT-2023)',
          'vehicle_current_mileage': 44800,
          'title': 'Brake Fluid Flush',
          'due_mileage': 44000,
          'remaining_km': -800,
          'status': 'OVERDUE',
        },
      ];

      await tester.pumpWidget(
        MaterialApp(
          home: MaintenanceRemindersScreen(initialReminders: reminders),
        ),
      );

      expect(find.text('Engine Oil Change'), findsOneWidget);
      expect(find.text('200 km remaining'), findsOneWidget);
      expect(find.text('Brake Fluid Flush'), findsOneWidget);
      expect(find.text('800 km overdue'), findsOneWidget);

      await tester.tap(find.widgetWithText(ElevatedButton, 'Complete').first);
      await tester.pumpAndSettle();

      expect(find.text('Complete Reminder'), findsOneWidget);
      await tester.tap(find.widgetWithText(ElevatedButton, 'Mark Completed'));
      await tester.pumpAndSettle();

      expect(find.text('Completed'), findsWidgets);
    },
  );

  testWidgets(
    'BranchManagerDashboard shows Pending Admin Approval when unapproved',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: BranchManagerDashboard(
            initialProfile: {
              'role': 'BRANCH_MANAGER',
              'is_approved': false,
              'approval_status': 'PENDING_ADMIN_APPROVAL',
            },
          ),
        ),
      );

      expect(find.text('Pending Admin Approval'), findsOneWidget);
      expect(find.text('Check Approval Status'), findsOneWidget);
    },
  );

  testWidgets('BranchManagerDashboard displays assigned branch when approved', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: BranchManagerDashboard(
          initialProfile: {
            'role': 'BRANCH_MANAGER',
            'is_approved': true,
            'approval_status': 'APPROVED',
            'branch_id': 5,
          },
          initialBranch: {
            'id': 5,
            'name': 'Blue Area Service Center',
            'workshop_name': 'AutoCare Premium Workshop',
            'city': 'Islamabad',
            'address': 'Jinnah Avenue',
          },
        ),
      ),
    );

    expect(find.text('Blue Area Service Center'), findsOneWidget);
    expect(find.text('Staff & Mechanics'), findsOneWidget);
    expect(find.text('Operating Hours'), findsOneWidget);
    expect(find.text('Branch Invoices'), findsOneWidget);
  });

  testWidgets('BranchManagerInviteScreen renders verified invitation details', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: BranchManagerInviteScreen(
          initialToken: 'test-uuid-token',
          initialInvitation: {
            'email': 'manager@example.com',
            'workshop_name': 'AutoCare Premium Workshop',
            'branch_name': 'Saddar Main Branch',
            'branch_city': 'Rawalpindi',
          },
        ),
      ),
    );

    expect(find.text('AutoCare Premium Workshop'), findsOneWidget);
    expect(find.textContaining('Saddar Main Branch'), findsOneWidget);
    expect(find.text('Register & Accept Invite'), findsOneWidget);
  });
}
